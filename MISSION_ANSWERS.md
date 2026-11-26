# Day 14 Lab - Mission Answers

## Part 1 - Localhost vs Production

### Exercise 1.1 - Anti-patterns

1. Khóa API và thông tin kết nối cơ sở dữ liệu mẫu nằm trực tiếp trong mã nguồn. Nếu dùng giá trị thật, chúng có thể lộ qua lịch sử Git.
2. Cấu hình như `DEBUG` và `MAX_TOKENS` là hằng số. Muốn đổi giữa dev và production phải sửa mã.
3. Uvicorn gắn cứng `localhost:8000`. Host loopback giới hạn kết nối từ bên ngoài container, còn cổng cố định có thể lệch với `PORT` do cloud cấp. 
4. Uvicorn bật `reload=True`. Thay đổi tệp có thể khiến server tự khởi động lại trong lúc phục vụ. 
5. Log dùng `print()` và in cả giá trị khóa mẫu. Với khóa thật, người có quyền đọc log có thể lấy được khóa.
6. Thiếu endpoint `/health` để hệ thống kiểm tra ứng dụng có còn phản hồi. Thiếu lifecycle hook của ứng dụng để dọn tài nguyên khi dừng.

### Exercise 1.2 - Kết quả chạy
```text
PS D:\AI\lab14> curl.exe -i -X POST 'http://localhost:8000/ask?question=Hello'
HTTP/1.1 200 OK
date: Thu, 26 Nov 2026 15:52:59 GMT
server: uvicorn
content-length: 103
content-type: application/json

{"answer":"Tôi là AI agent được deploy lên cloud. Câu hỏi của bạn đã được nhận."}
```
Gọi `POST /ask?question=Hello` trên bản develop. Tham số `question` nằm trong URL theo hướng dẫn K5. Kết quả HTTP `200` và trường `answer` trong output cho thấy agent đã nhận câu hỏi và trả lời bằng mock LLM. Bản develop chưa sẵn sàng cho production vì cổng `8000` được đặt cố định, Uvicorn bật `reload` và ứng dụng thiếu endpoint `/health` để nền tảng kiểm tra trạng thái.

### Exercise 1.3 - So sánh

| Hạng mục | Develop | Production | Lý do |
|---|---|---|---|
| Config | Giá trị đặt trong mã nguồn | `Settings` đọc biến môi trường | Dùng cùng mã nguồn cho nhiều môi trường |
| Host và port | Gắn cứng `localhost:8000` | Dùng `settings.host` và `settings.port` | App có thể nhận kết nối từ ngoài container và dùng cổng nền tảng cấp |
| Secret | Giá trị mẫu đặt trong mã nguồn và bị in ra log | Đọc `OPENAI_API_KEY` và `AGENT_API_KEY` từ môi trường | Giảm nguy cơ để lộ key trong Git hoặc log |
| Health check | Thiếu `/health` | Có `/health` và `/ready` | Phân biệt process còn sống với khả năng nhận tải |
| Logging | In chuỗi debug bằng `print()` | Dùng logger và ghi các event dạng JSON | Dễ lọc log theo event, ví dụ khi tìm các lượt gọi agent |
| Shutdown | Ứng dụng thiếu hook dọn tài nguyên | FastAPI dùng `lifespan` cho startup và shutdown | Có chỗ dọn tài nguyên sau khi Uvicorn xử lý request đang chạy |

## Part 2 - Docker

### Exercise 2.1 - Dockerfile develop

1. Base image là `python:3.11`, cung cấp Python và thư viện hệ thống.
2. `WORKDIR /app` đặt thư mục làm việc cho các bước build và lệnh chạy.
3. Copy requirements trước source để dùng lại layer cài thư viện khi chỉ đổi code.
4. `ENTRYPOINT` xác định chương trình chính khi container khởi động. Với dạng exec, `CMD` cung cấp đối số mặc định cho `ENTRYPOINT`. Khi image chưa cấu hình `ENTRYPOINT`, `CMD` cung cấp lệnh mặc định. Đối số sau tên image trong `docker run` thay `CMD`. Muốn đổi chương trình chính, dùng `--entrypoint`. Dockerfile develop dùng `CMD ["python", "app.py"]`, nên mặc định chạy `python app.py`.

### Exercise 2.2 - Build và chạy container develop

Dockerfile khai báo `EXPOSE 8000` để ghi nhận cổng của app. Lượt kiểm tra dùng `-p 127.0.0.1:18000:8000` để chuyển tiếp cổng 18000 trên máy host tới cổng 8000 của container. Gọi `POST /ask` với tham số query `question` theo hướng dẫn K5 trả HTTP `200`. Response nhận được là:

```json
{"answer":"Container là cách đóng gói app để chạy ở mọi nơi. Build once, run anywhere!"}
```

`docker images` hiển thị **426 MB** ở cột `CONTENT SIZE`. `docker image inspect` trả giá trị chính xác **426.319.948 byte**, tương đương **426,32 MB**.

### Exercise 2.3 - Multi-stage build

- **Stage 1 (builder)** dùng `python:3.11-slim`, cài công cụ build như `gcc` và `libpq-dev`, rồi cài dependency Python từ `requirements.txt`.
- **Stage 2 (runtime)** bắt đầu lại từ `python:3.11-slim`, chỉ lấy dependency đã cài và mã ứng dụng cần để chạy. Uvicorn chạy bằng user thường.
- Image cuối nhỏ hơn nhờ base slim và việc chỉ copy tệp cần chạy. Toolchain và các layer phục vụ cài dependency nằm ở stage builder.

Image production được build từ gốc repo với `docker build -f 02-docker/production/Dockerfile -t day14-docker-production:local .`. Kết quả đo hai image trên cùng Docker Desktop:

| Image | `DISK USAGE` trong `docker images` | `CONTENT SIZE` trong `docker images` | Content size chính xác (MB) |
|---|---:|---:|---:|
| Develop | 1,67 GB | 426 MB | 426,32 |
| Production | 240 MB | 57,4 MB | 57,41 |

Dùng số byte chính xác từ `docker image inspect` để so sánh content size. Image production **giảm 86,53%**, tính bằng `(426.319.948 − 57.408.991) / 426.319.948 × 100%`. Với cột disk usage, mức giảm xấp xỉ **85,6%** theo số Docker đã làm tròn.

### Exercise 2.4 - Docker Compose stack

```text
Client → Nginx (:80) → Agent (:8000)
                         ├── Redis (:6379)
                         └── Qdrant (:6333)
```

Docker Compose khởi động bốn service gồm `nginx`, `agent`, `redis` và `qdrant`. Client gọi Nginx qua cổng host `80`, rồi Nginx chuyển tiếp request tới `agent:8000` trên mạng nội bộ. Agent được cấu hình với `redis:6379` cho cache và state, cùng `qdrant:6333` cho kho vector phục vụ RAG. Compose chờ Redis và Qdrant healthy trước khi khởi động agent. Trong lượt kiểm tra local, agent trả lời bằng mock LLM.

| Request qua Nginx | Kết quả |
|---|---|
| `GET http://localhost/health` | HTTP `200` |
| `POST http://localhost/ask` với JSON có trường `question` | HTTP `200`, có câu trả lời mock |

## Part 3 - Cloud Deployment

### Exercise 3.1 - Railway

Tôi deploy agent Part 6 từ thư mục `06-lab-complete/` lên Railway bằng `railway up`. Service `day14-agent` chạy trong môi trường `production` của project `brilliant-charisma` và kết nối với Redis cùng project. [`railway.toml`](06-lab-complete/railway.toml) chọn Dockerfile để build và dùng `/health` làm health check. Các biến `AGENT_API_KEY`, `REDIS_URL` và `ENVIRONMENT` được đặt trong Railway Variables.

**URL public** [https://day14-agent-production-ab73daf0.up.railway.app](https://day14-agent-production-ab73daf0.up.railway.app)

| Kiểm tra qua HTTPS | Kết quả thực tế |
|---|---:|
| `GET /health` | `200` |
| `GET /ready` | `200` |
| `POST /ask` thiếu `X-API-Key` | `401` |
| `POST /ask` có `X-API-Key` hợp lệ | `200` |

`/health` xác nhận app còn phản hồi. `/ready` xác nhận app kết nối được Redis. Hai lượt `POST /ask` xác nhận endpoint yêu cầu API key và chấp nhận key hợp lệ.

Lệnh và output PowerShell nguyên văn nằm trong [DEPLOYMENT.md](DEPLOYMENT.md). Bằng chứng (Screenshot) gồm: [dashboard có app và Redis Online](screenshots/dashboard.png), [deployment ở trạng thái Active](screenshots/running.png) và [kết quả kiểm tra bốn request](screenshots/test.png).

### Exercise 3.2 - So sánh Railway và Render

| Hạng mục | Railway | Render |
|---|---|---|
| File cấu hình | `railway.toml` của Part 6 chọn Dockerfile để build service app | `render.yaml` mẫu là Blueprint khai báo web service, runtime Python và Redis |
| Redis | Tạo Redis cùng project và tham chiếu `REDIS_URL` từ app | Blueprint mẫu khai báo service Redis `agent-cache`. Khi triển khai agent Part 6, cấu hình `REDIS_URL` cho app |
| Health check | `healthcheckPath = "/health"` trong TOML | `healthCheckPath: /health` trên web service trong YAML |

Trong bài này, `railway.toml` tập trung vào cách build và chạy app, còn Redis được tạo riêng trong project Railway. Blueprint Render mô tả cả web service và Redis trong cùng một file để tái tạo cấu hình các service từ repo. Cả hai dùng biến môi trường cho cấu hình runtime và secret. [Cấu hình Railway](06-lab-complete/railway.toml) · [Blueprint Render mẫu](03-cloud-deployment/render/render.yaml)

### Exercise 3.3 - Cloud Run

1. `cloudbuild.yaml` cài dependency và chạy test với `pytest`.
2. Pipeline build image, gắn tag commit SHA và `latest`, rồi push lên registry.
3. Cloud Run deploy image theo tag SHA, nhận biến môi trường và secret từ Secret Manager.
4. `service.yaml` mô tả tài nguyên, concurrency, timeout, giới hạn autoscaling và các health probe.

## Part 4 - API Security

### Exercise 4.1 - API key

Trong bản develop, `POST /ask` gọi dependency `verify_api_key`. Hàm lấy header `X-API-Key` và đối chiếu với `AGENT_API_KEY`. Thiếu header trả `401`, key sai trả `403` và key đúng cho phép xử lý request. Để rotate key, cập nhật biến môi trường, khởi động lại service để nạp giá trị mới và cập nhật key phía client.
#### Thiếu API key
```text
PS D:\AI\lab14> '{"question":"Hello"}' | curl.exe -sS -i -H 'Content-Type: application/json' --data-binary '@-' 'http://localhost:8000/ask'
HTTP/1.1 401 Unauthorized
date: Thu, 26 Nov 2026 15:28:05 GMT
server: uvicorn
content-length: 67
content-type: application/json

{"detail":"Missing API key. Include header: X-API-Key: <your-key>"}
```

#### Key hợp lệ
``` text
PS D:\AI\lab14> '{"question":"Hello"}' | curl.exe -sS -i -H 'Content-Type: application/json' -H 'X-API-Key: secret-key-123' --data-binary '@-' 'http://localhost:8000/ask'
HTTP/1.1 200 OK
date: Thu, 26 Nov 2026 15:28:48 GMT
server: uvicorn
content-length: 122
content-type: application/json

{"question":"Hello","answer":"Tôi là AI agent được deploy lên cloud. Câu hỏi của bạn đã được nhận."}
```

### Exercise 4.2 - JWT

Gửi thông tin đăng nhập tài khoản mẫu `student` đến `POST /auth/token` để lấy `access_token`. Server ký JWT bằng `HS256`. Token mang định danh người dùng, role và hạn 60 phút. Khi gọi `POST /ask` với `Authorization: Bearer <token>`, server xác minh chữ ký và thời hạn trước khi dùng role để áp dụng giới hạn. Lượt gọi với token hợp lệ trả `HTTP/1.1 200 OK` trong output `curl -i`.

```text
PS D:\AI\lab14> $login = '{"username":"student","password":"demo123"}' | curl.exe -fsS -H 'Content-Type: application/json' --data-binary '@-' 'http://localhost:8000/auth/token' | ConvertFrom-Json
PS D:\AI\lab14> $token = $login.access_token
PS D:\AI\lab14> '{"question":"Explain JWT"}' | curl.exe -sS -i -H 'Content-Type: application/json' -H "Authorization: Bearer $token" --data-binary '@-' 'http://localhost:8000/ask'
HTTP/1.1 200 OK
date: Thu, 26 Nov 2026 15:39:10 GMT
server: uvicorn
content-length: 215
content-type: application/json
x-content-type-options: nosniff
x-frame-options: DENY
x-xss-protection: 1; mode=block
referrer-policy: strict-origin-when-cross-origin

{"question":"Explain JWT","answer":"Đây là câu trả lời từ AI agent (mock). Trong production, đây sẽ là response từ OpenAI/Anthropic.","usage":{"requests_remaining":9,"budget_remaining_usd":2.1e-05}}
```

### Exercise 4.3 - Rate limiting

1. **Algorithm nào được dùng?** Sliding window 60 giây theo từng tài khoản. Khi có request mới, bộ giới hạn bỏ timestamp ngoài cửa sổ và đếm các lượt còn lại. Nếu còn lượt, hệ thống ghi timestamp mới và cho request đi qua. Nếu đã chạm giới hạn, API trả `429 Too Many Requests`.
2. **Limit là bao nhiêu?** Mỗi tài khoản role `user` được gọi tối đa **10 request trong 60 giây**. Mỗi tài khoản role `admin` được gọi tối đa **100 request trong 60 giây**.
3. **Làm sao bypass limit cho admin?** Server xác thực JWT rồi đọc `role`. Khi `role == "admin"`, server chọn `rate_limiter_admin` thay cho `rate_limiter_user`. Nhờ vậy admin bỏ qua ngưỡng 10 request/phút và vẫn nhận `429` nếu vượt ngưỡng 100 request/phút.

```text
PS D:\AI\lab14> $token = $login.access_token
PS D:\AI\lab14> for ($i = 1; $i -le 20; $i++) {
>>     Write-Host "`nRequest $i"
>>     $body = @{ question = "Test $i" } | ConvertTo-Json -Compress
>>     $body | curl.exe -sS -i -H 'Content-Type: application/json' -H "Authorization: Bearer $token" --data-binary '@-' 'http://localhost:8000/ask'
>> }

Request 1
HTTP/1.1 200 OK
date: Thu, 26 Nov 2026 15:42:05 GMT
server: uvicorn
content-length: 210
content-type: application/json
x-content-type-options: nosniff
x-frame-options: DENY
x-xss-protection: 1; mode=block
referrer-policy: strict-origin-when-cross-origin

{"question":"Test 1","answer":"Đây là câu trả lời từ AI agent (mock). Trong production, đây sẽ là response từ OpenAI/Anthropic.","usage":{"requests_remaining":9,"budget_remaining_usd":4.2e-05}}
Request 2
HTTP/1.1 200 OK
date: Thu, 26 Nov 2026 15:42:06 GMT
server: uvicorn
content-length: 210
content-type: application/json
x-content-type-options: nosniff
x-frame-options: DENY
x-xss-protection: 1; mode=block
referrer-policy: strict-origin-when-cross-origin

{"question":"Test 2","answer":"Đây là câu trả lời từ AI agent (mock). Trong production, đây sẽ là response từ OpenAI/Anthropic.","usage":{"requests_remaining":8,"budget_remaining_usd":6.3e-05}}
Request 3
HTTP/1.1 200 OK
date: Thu, 26 Nov 2026 15:42:06 GMT
server: uvicorn
content-length: 210
content-type: application/json
x-content-type-options: nosniff
x-frame-options: DENY
x-xss-protection: 1; mode=block
referrer-policy: strict-origin-when-cross-origin

{"question":"Test 3","answer":"Đây là câu trả lời từ AI agent (mock). Trong production, đây sẽ là response từ OpenAI/Anthropic.","usage":{"requests_remaining":7,"budget_remaining_usd":8.4e-05}}
Request 4
HTTP/1.1 200 OK
date: Thu, 26 Nov 2026 15:42:06 GMT
server: uvicorn
content-length: 188
content-type: application/json
x-content-type-options: nosniff
x-frame-options: DENY
x-xss-protection: 1; mode=block
referrer-policy: strict-origin-when-cross-origin

{"question":"Test 4","answer":"Tôi là AI agent được deploy lên cloud. Câu hỏi của bạn đã được nhận.","usage":{"requests_remaining":6,"budget_remaining_usd":0.000103}}
Request 5
HTTP/1.1 200 OK
date: Thu, 26 Nov 2026 15:42:06 GMT
server: uvicorn
content-length: 188
content-type: application/json
x-content-type-options: nosniff
x-frame-options: DENY
x-xss-protection: 1; mode=block
referrer-policy: strict-origin-when-cross-origin

{"question":"Test 5","answer":"Tôi là AI agent được deploy lên cloud. Câu hỏi của bạn đã được nhận.","usage":{"requests_remaining":5,"budget_remaining_usd":0.000121}}
Request 6
HTTP/1.1 200 OK
date: Thu, 26 Nov 2026 15:42:06 GMT
server: uvicorn
content-length: 211
content-type: application/json
x-content-type-options: nosniff
x-frame-options: DENY
x-xss-protection: 1; mode=block
referrer-policy: strict-origin-when-cross-origin

{"question":"Test 6","answer":"Đây là câu trả lời từ AI agent (mock). Trong production, đây sẽ là response từ OpenAI/Anthropic.","usage":{"requests_remaining":4,"budget_remaining_usd":0.000142}}
Request 7
HTTP/1.1 200 OK
date: Thu, 26 Nov 2026 15:42:06 GMT
server: uvicorn
content-length: 180
content-type: application/json
x-content-type-options: nosniff
x-frame-options: DENY
x-xss-protection: 1; mode=block
referrer-policy: strict-origin-when-cross-origin

{"question":"Test 7","answer":"Agent đang hoạt động tốt! (mock response) Hỏi thêm câu hỏi đi nhé.","usage":{"requests_remaining":3,"budget_remaining_usd":0.000158}}
Request 8
HTTP/1.1 200 OK
date: Thu, 26 Nov 2026 15:42:06 GMT
server: uvicorn
content-length: 211
content-type: application/json
x-content-type-options: nosniff
x-frame-options: DENY
x-xss-protection: 1; mode=block
referrer-policy: strict-origin-when-cross-origin

{"question":"Test 8","answer":"Đây là câu trả lời từ AI agent (mock). Trong production, đây sẽ là response từ OpenAI/Anthropic.","usage":{"requests_remaining":2,"budget_remaining_usd":0.000179}}
Request 9
HTTP/1.1 200 OK
date: Thu, 26 Nov 2026 15:42:06 GMT
server: uvicorn
content-length: 209
content-type: application/json
x-content-type-options: nosniff
x-frame-options: DENY
x-xss-protection: 1; mode=block
referrer-policy: strict-origin-when-cross-origin

{"question":"Test 9","answer":"Đây là câu trả lời từ AI agent (mock). Trong production, đây sẽ là response từ OpenAI/Anthropic.","usage":{"requests_remaining":1,"budget_remaining_usd":0.0002}}
Request 10
HTTP/1.1 200 OK
date: Thu, 26 Nov 2026 15:42:06 GMT
server: uvicorn
content-length: 212
content-type: application/json
x-content-type-options: nosniff
x-frame-options: DENY
x-xss-protection: 1; mode=block
referrer-policy: strict-origin-when-cross-origin

{"question":"Test 10","answer":"Đây là câu trả lời từ AI agent (mock). Trong production, đây sẽ là response từ OpenAI/Anthropic.","usage":{"requests_remaining":0,"budget_remaining_usd":0.000221}}
Request 11
HTTP/1.1 429 Too Many Requests
date: Thu, 26 Nov 2026 15:42:06 GMT
server: uvicorn
x-ratelimit-limit: 10
x-ratelimit-remaining: 0
x-ratelimit-reset: 1795707787
retry-after: 59
content-length: 98
content-type: application/json
x-content-type-options: nosniff
x-frame-options: DENY
x-xss-protection: 1; mode=block
referrer-policy: strict-origin-when-cross-origin

{"detail":{"error":"Rate limit exceeded","limit":10,"window_seconds":60,"retry_after_seconds":59}}
Request 12
HTTP/1.1 429 Too Many Requests
date: Thu, 26 Nov 2026 15:42:06 GMT
server: uvicorn
x-ratelimit-limit: 10
x-ratelimit-remaining: 0
x-ratelimit-reset: 1795707787
retry-after: 59
content-length: 98
content-type: application/json
x-content-type-options: nosniff
x-frame-options: DENY
x-xss-protection: 1; mode=block
referrer-policy: strict-origin-when-cross-origin

{"detail":{"error":"Rate limit exceeded","limit":10,"window_seconds":60,"retry_after_seconds":59}}
Request 13
HTTP/1.1 429 Too Many Requests
date: Thu, 26 Nov 2026 15:42:07 GMT
server: uvicorn
x-ratelimit-limit: 10
x-ratelimit-remaining: 0
x-ratelimit-reset: 1795707787
retry-after: 59
content-length: 98
content-type: application/json
x-content-type-options: nosniff
x-frame-options: DENY
x-xss-protection: 1; mode=block
referrer-policy: strict-origin-when-cross-origin

{"detail":{"error":"Rate limit exceeded","limit":10,"window_seconds":60,"retry_after_seconds":59}}
Request 14
HTTP/1.1 429 Too Many Requests
date: Thu, 26 Nov 2026 15:42:07 GMT
server: uvicorn
x-ratelimit-limit: 10
x-ratelimit-remaining: 0
x-ratelimit-reset: 1795707787
retry-after: 59
content-length: 98
content-type: application/json
x-content-type-options: nosniff
x-frame-options: DENY
x-xss-protection: 1; mode=block
referrer-policy: strict-origin-when-cross-origin

{"detail":{"error":"Rate limit exceeded","limit":10,"window_seconds":60,"retry_after_seconds":59}}
Request 15
HTTP/1.1 429 Too Many Requests
date: Thu, 26 Nov 2026 15:42:07 GMT
server: uvicorn
x-ratelimit-limit: 10
x-ratelimit-remaining: 0
x-ratelimit-reset: 1795707788
retry-after: 59
content-length: 98
content-type: application/json
x-content-type-options: nosniff
x-frame-options: DENY
x-xss-protection: 1; mode=block
referrer-policy: strict-origin-when-cross-origin

{"detail":{"error":"Rate limit exceeded","limit":10,"window_seconds":60,"retry_after_seconds":59}}
Request 16
HTTP/1.1 429 Too Many Requests
date: Thu, 26 Nov 2026 15:42:07 GMT
server: uvicorn
x-ratelimit-limit: 10
x-ratelimit-remaining: 0
x-ratelimit-reset: 1795707788
retry-after: 59
content-length: 98
content-type: application/json
x-content-type-options: nosniff
x-frame-options: DENY
x-xss-protection: 1; mode=block
referrer-policy: strict-origin-when-cross-origin

{"detail":{"error":"Rate limit exceeded","limit":10,"window_seconds":60,"retry_after_seconds":59}}
Request 17
HTTP/1.1 429 Too Many Requests
date: Thu, 26 Nov 2026 15:42:07 GMT
server: uvicorn
x-ratelimit-limit: 10
x-ratelimit-remaining: 0
x-ratelimit-reset: 1795707788
retry-after: 59
content-length: 98
content-type: application/json
x-content-type-options: nosniff
x-frame-options: DENY
x-xss-protection: 1; mode=block
referrer-policy: strict-origin-when-cross-origin

{"detail":{"error":"Rate limit exceeded","limit":10,"window_seconds":60,"retry_after_seconds":59}}
Request 18
HTTP/1.1 429 Too Many Requests
date: Thu, 26 Nov 2026 15:42:07 GMT
server: uvicorn
x-ratelimit-limit: 10
x-ratelimit-remaining: 0
x-ratelimit-reset: 1795707788
retry-after: 59
content-length: 98
content-type: application/json
x-content-type-options: nosniff
x-frame-options: DENY
x-xss-protection: 1; mode=block
referrer-policy: strict-origin-when-cross-origin

{"detail":{"error":"Rate limit exceeded","limit":10,"window_seconds":60,"retry_after_seconds":59}}
Request 19
HTTP/1.1 429 Too Many Requests
date: Thu, 26 Nov 2026 15:42:07 GMT
server: uvicorn
x-ratelimit-limit: 10
x-ratelimit-remaining: 0
x-ratelimit-reset: 1795707788
retry-after: 59
content-length: 98
content-type: application/json
x-content-type-options: nosniff
x-frame-options: DENY
x-xss-protection: 1; mode=block
referrer-policy: strict-origin-when-cross-origin

{"detail":{"error":"Rate limit exceeded","limit":10,"window_seconds":60,"retry_after_seconds":59}}
Request 20
HTTP/1.1 429 Too Many Requests
date: Thu, 26 Nov 2026 15:42:07 GMT
server: uvicorn
x-ratelimit-limit: 10
x-ratelimit-remaining: 0
x-ratelimit-reset: 1795707788
retry-after: 58
content-length: 98
content-type: application/json
x-content-type-options: nosniff
x-frame-options: DENY
x-xss-protection: 1; mode=block
referrer-policy: strict-origin-when-cross-origin

{"detail":{"error":"Rate limit exceeded","limit":10,"window_seconds":60,"retry_after_seconds":58}}
```

Khi gọi liên tiếp bằng JWT của `student`, 10 request đầu trả `200` và request thứ 11 trả `429`. Header `Retry-After` trong output `curl -i` cho client biết nên đợi 59 giây ở lượt này.

### Exercise 4.4 - Cost guard

**Cách làm cho ngân sách 10 USD/tháng trên mỗi người dùng**

1. Dùng ID người dùng đã xác thực và tháng hiện tại theo UTC để tạo khóa Redis `budget:{user_id}:{YYYY-MM}`. Khóa mới có mức chi tiêu ban đầu bằng 0.
2. Trước khi gọi LLM, tính khoản cần giữ trước từ số token đầu vào, giới hạn token đầu ra của request và đơn giá tương ứng. Nếu **chi phí đã dùng + khoản cần giữ** vượt 10 USD, `check_budget` trả `False` và API trả HTTP `402`. Nếu còn đủ, giữ khoản này trong Redis và trả `True`. Kiểm tra và giữ tiền trong cùng một thao tác nguyên tử để các request đồng thời dùng chung số dư.
3. Khi có số token thực tế, cập nhật phần chênh lệch. Nếu request thất bại trước khi phát sinh chi phí, hoàn lại khoản đã giữ. Đầu tháng tiếp theo, khóa tháng mới bắt đầu với ngân sách mới. Đặt TTL cho khóa cũ để Redis tự dọn sau kỳ tính phí.

**Vì sao cần cả hai?** Rate limit giới hạn số request theo thời gian. Cost guard giới hạn số tiền theo kỳ. Một người dùng gọi ít request vẫn có thể tốn nhiều tiền nếu mỗi request dùng nhiều token.

Bản demo Part 4 lưu chi phí trong RAM và dùng ngưỡng theo ngày là 1 USD mỗi người dùng và 10 USD cho toàn dịch vụ. Trong response `/ask` ở trên, trường `budget_remaining_usd` được gán bằng `usage.total_cost_usd`, nên giá trị hiển thị là chi phí đã tích lũy. Agent Part 6 lưu tổng chi phí theo tháng trong Redis cho toàn dịch vụ và đã được kiểm tra trả HTTP `402` với ngân sách thử rất nhỏ.

## Part 5 - Scaling & Reliability

### Exercise 5.1 - Health và readiness

- `GET /health` là liveness probe, cho biết tiến trình còn phản hồi. Lượt thử app mẫu trả HTTP `200` và endpoint có thông tin uptime cùng trạng thái kiểm tra bộ nhớ.
- `GET /ready` cho biết instance có thể nhận traffic. App mẫu dùng cờ `_is_ready` trong `lifespan`, trả `200` sau khi khởi động xong và `503` nếu cờ ở trạng thái chưa sẵn sàng. Lượt thử sau startup trả HTTP `200`.

Hai probe phục vụ hai quyết định khác nhau. Hệ thống dùng liveness để phát hiện tiến trình bị treo và readiness để quyết định có gửi request đến instance hay không.

### Exercise 5.2 - Graceful shutdown

Khi nhận `SIGTERM`, Uvicorn ngừng nhận kết nối mới và chờ request đang xử lý hoàn thành trong thời gian cho phép. Sau đó FastAPI chạy phần shutdown của `lifespan`, đặt app về trạng thái chưa sẵn sàng và tiến trình thoát.

**Request hoàn thành.** Trong lượt kiểm tra trực tiếp app mẫu trên Linux, `SIGTERM` được gửi khi `POST /ask` đang xử lý câu hỏi `Long task`. Request vẫn trả HTTP `200` và tiến trình thoát với mã `0`.

### Exercise 5.3 - Stateless design

Mỗi replica có vùng nhớ riêng. Nếu replica A lưu cuộc trò chuyện trong RAM, request kế tiếp đến replica B sẽ thiếu các tin nhắn A đã lưu. Trong stack Compose, agent lưu lịch sử vào Redis theo khóa `session:{session_id}`. Mọi replica đọc và cập nhật cùng bản ghi khi nhận cùng `session_id`. Phiên có TTL mặc định 3.600 giây để lịch sử cũ tự hết hạn.

### Exercise 5.4 - Load balancing

Stack chạy ba replica của service `agent` với `--scale agent=3`. Trong lượt chạy thủ công bên dưới, client gọi `POST /chat` qua Nginx ở cổng host `8080`, rồi Nginx chuyển request đến các replica trên mạng Compose.

Cả 10 request trả HTTP `200`. Trường `served_by` cho thấy ba replica lần lượt phục vụ 4, 3 và 3 request. Nếu một upstream gặp lỗi kết nối, timeout hoặc HTTP `503`, cấu hình `proxy_next_upstream` cho phép Nginx thử upstream khác khi request đủ điều kiện retry.
```text
(.venv) PS D:\AI\lab14\K5-L3B-DAY14-LeNguyenAnhKhoi-2A202603755-Deployment-Benchmark-Observability\05-scaling-reliability\production> docker compose -p k5-day14-scaling ps
NAME                       IMAGE                    COMMAND                  SERVICE   CREATED          STATUS                    PORTS
k5-day14-scaling-agent-1   k5-day14-scaling-agent   "python -m uvicorn a…"   agent     58 seconds ago   Up 44 seconds (healthy)   8000/tcp
k5-day14-scaling-agent-2   k5-day14-scaling-agent   "python -m uvicorn a…"   agent     58 seconds ago   Up 45 seconds (healthy)   8000/tcp
k5-day14-scaling-agent-3   k5-day14-scaling-agent   "python -m uvicorn a…"   agent     58 seconds ago   Up 45 seconds (healthy)   8000/tcp
k5-day14-scaling-nginx-1   nginx:alpine             "/docker-entrypoint.…"   nginx     57 seconds ago   Up 44 seconds             0.0.0.0:8080->80/tcp, [::]:8080->80/tcp
k5-day14-scaling-redis-1   redis:7-alpine           "docker-entrypoint.s…"   redis     58 seconds ago   Up 56 seconds (healthy)   6379/tcp
(.venv) PS D:\AI\lab14\K5-L3B-DAY14-LeNguyenAnhKhoi-2A202603755-Deployment-Benchmark-Observability\05-scaling-reliability\production> for ($i = 1; $i -le 10; $i++) {
>>     Write-Host "`nRequest $i"
>>     $body = @{ question = "Request $i" } | ConvertTo-Json -Compress
>>     $body | curl.exe -sS -i -X POST 'http://localhost:8080/chat' -H 'Content-Type: application/json' --data-binary '@-'
>> }

Request 1
HTTP/1.1 200 OK
Server: nginx/1.31.2
Date: Thu, 26 Nov 2026 16:05:43 GMT
Content-Type: application/json
Content-Length: 235
Connection: keep-alive
X-Served-By: 172.24.0.5:8000

{"session_id":"03280138-59ad-4c61-9974-eea1fd8e032c","question":"Request 1","answer":"Tôi là AI agent được deploy lên cloud. Câu hỏi của bạn đã được nhận.","turn":2,"served_by":"instance-5b61e4","storage":"redis"}
Request 2
HTTP/1.1 200 OK
Server: nginx/1.31.2
Date: Thu, 26 Nov 2026 16:05:43 GMT
Content-Type: application/json
Content-Length: 258
Connection: keep-alive
X-Served-By: 172.24.0.3:8000

{"session_id":"df2734b8-196c-483d-a223-112dbf61a1e1","question":"Request 2","answer":"Đây là câu trả lời từ AI agent (mock). Trong production, đây sẽ là response từ OpenAI/Anthropic.","turn":2,"served_by":"instance-d23848","storage":"redis"}
Request 3
HTTP/1.1 200 OK
Server: nginx/1.31.2
Date: Thu, 26 Nov 2026 16:05:43 GMT
Content-Type: application/json
Content-Length: 235
Connection: keep-alive
X-Served-By: 172.24.0.4:8000

{"session_id":"56f8765a-9334-404c-a84a-7e577b426dc1","question":"Request 3","answer":"Tôi là AI agent được deploy lên cloud. Câu hỏi của bạn đã được nhận.","turn":2,"served_by":"instance-e1845c","storage":"redis"}
Request 4
HTTP/1.1 200 OK
Server: nginx/1.31.2
Date: Thu, 26 Nov 2026 16:05:43 GMT
Content-Type: application/json
Content-Length: 227
Connection: keep-alive
X-Served-By: 172.24.0.5:8000

{"session_id":"b3882fad-c147-4ab9-80e5-4c5cfe785a58","question":"Request 4","answer":"Agent đang hoạt động tốt! (mock response) Hỏi thêm câu hỏi đi nhé.","turn":2,"served_by":"instance-5b61e4","storage":"redis"}
Request 5
HTTP/1.1 200 OK
Server: nginx/1.31.2
Date: Thu, 26 Nov 2026 16:05:43 GMT
Content-Type: application/json
Content-Length: 258
Connection: keep-alive
X-Served-By: 172.24.0.3:8000

{"session_id":"8279c3c7-0519-467b-83db-5d8f22eb68a9","question":"Request 5","answer":"Đây là câu trả lời từ AI agent (mock). Trong production, đây sẽ là response từ OpenAI/Anthropic.","turn":2,"served_by":"instance-d23848","storage":"redis"}
Request 6
HTTP/1.1 200 OK
Server: nginx/1.31.2
Date: Thu, 26 Nov 2026 16:05:44 GMT
Content-Type: application/json
Content-Length: 235
Connection: keep-alive
X-Served-By: 172.24.0.4:8000

{"session_id":"fa279a2a-dad1-4ca1-b931-8dd8916495a3","question":"Request 6","answer":"Tôi là AI agent được deploy lên cloud. Câu hỏi của bạn đã được nhận.","turn":2,"served_by":"instance-e1845c","storage":"redis"}
Request 7
HTTP/1.1 200 OK
Server: nginx/1.31.2
Date: Thu, 26 Nov 2026 16:05:44 GMT
Content-Type: application/json
Content-Length: 258
Connection: keep-alive
X-Served-By: 172.24.0.5:8000

{"session_id":"47f82c8f-e0b8-4ed2-be42-7f0778b9f586","question":"Request 7","answer":"Đây là câu trả lời từ AI agent (mock). Trong production, đây sẽ là response từ OpenAI/Anthropic.","turn":2,"served_by":"instance-5b61e4","storage":"redis"}
Request 8
HTTP/1.1 200 OK
Server: nginx/1.31.2
Date: Thu, 26 Nov 2026 16:05:44 GMT
Content-Type: application/json
Content-Length: 235
Connection: keep-alive
X-Served-By: 172.24.0.3:8000

{"session_id":"207b7330-5700-4d61-9b1a-33b9d0c2e6d1","question":"Request 8","answer":"Tôi là AI agent được deploy lên cloud. Câu hỏi của bạn đã được nhận.","turn":2,"served_by":"instance-d23848","storage":"redis"}
Request 9
HTTP/1.1 200 OK
Server: nginx/1.31.2
Date: Thu, 26 Nov 2026 16:05:44 GMT
Content-Type: application/json
Content-Length: 227
Connection: keep-alive
X-Served-By: 172.24.0.4:8000

{"session_id":"2cf7c43c-1207-428a-a873-d9d4a2a24ab3","question":"Request 9","answer":"Agent đang hoạt động tốt! (mock response) Hỏi thêm câu hỏi đi nhé.","turn":2,"served_by":"instance-e1845c","storage":"redis"}
Request 10
HTTP/1.1 200 OK
Server: nginx/1.31.2
Date: Thu, 26 Nov 2026 16:05:44 GMT
Content-Type: application/json
Content-Length: 228
Connection: keep-alive
X-Served-By: 172.24.0.5:8000

{"session_id":"d9028c77-1394-46c9-bd91-02a7965aeb67","question":"Request 10","answer":"Agent đang hoạt động tốt! (mock response) Hỏi thêm câu hỏi đi nhé.","turn":2,"served_by":"instance-5b61e4","storage":"redis"}
```
### Exercise 5.5 - Kiểm tra stateless

`test_stateless.py` gửi năm câu hỏi liên tiếp, dùng lại cùng `session_id`, rồi gọi `GET /chat/{session_id}/history`. Mỗi lượt lưu một câu hỏi và một câu trả lời, nên cần thấy đủ 10 tin nhắn. Kết quả có cả 10 tin nhắn trong cùng phiên dù request đi qua ba replica. Phép thử xác nhận lịch sử được chia sẻ qua Redis khi các lượt gọi đổi replica.

```text
(.venv) PS D:\AI\lab14\K5-L3B-DAY14-LeNguyenAnhKhoi-2A202603755-Deployment-Benchmark-Observability\05-scaling-reliability\production> & ..\..\.venv\Scripts\python.exe -B -X utf8 .\test_stateless.py
============================================================
Stateless Scaling Demo
============================================================

Session ID: 96c631c0-3303-4552-a8f2-e7bcf17cf7b8

Request 1: [instance-d23848]
  Q: What is Docker?
  A: Container là cách đóng gói app để chạy ở mọi nơi. Build once, run anywhere!...

Request 2: [instance-e1845c]
  Q: Why do we need containers?
  A: Đây là câu trả lời từ AI agent (mock). Trong production, đây sẽ là response từ O...

Request 3: [instance-5b61e4]
  Q: What is Kubernetes?
  A: Agent đang hoạt động tốt! (mock response) Hỏi thêm câu hỏi đi nhé....

Request 4: [instance-d23848]
  Q: How does load balancing work?
  A: Đây là câu trả lời từ AI agent (mock). Trong production, đây sẽ là response từ O...

Request 5: [instance-e1845c]
  Q: What is Redis used for?
  A: Tôi là AI agent được deploy lên cloud. Câu hỏi của bạn đã được nhận....

------------------------------------------------------------
Total requests: 5
Instances used: {'instance-e1845c', 'instance-d23848', 'instance-5b61e4'}
✅ All requests served despite different instances!

--- Conversation History ---
Total messages: 10
  [user]: What is Docker?...
  [assistant]: Container là cách đóng gói app để chạy ở mọi nơi. Build once...
  [user]: Why do we need containers?...
  [assistant]: Đây là câu trả lời từ AI agent (mock). Trong production, đây...
  [user]: What is Kubernetes?...
  [assistant]: Agent đang hoạt động tốt! (mock response) Hỏi thêm câu hỏi đ...
  [user]: How does load balancing work?...
  [assistant]: Đây là câu trả lời từ AI agent (mock). Trong production, đây...
  [user]: What is Redis used for?...
  [assistant]: Tôi là AI agent được deploy lên cloud. Câu hỏi của bạn đã đư...

✅ Session history preserved across all instances via Redis!
```

## Part 6 - Production readiness

Script chấm gốc chạy trong môi trường Linux trên Docker Desktop, báo 12/12 tiêu chí và 41/41 checks. Image đo được 63 MB theo script.

```text
🔎 Kiểm tra /lab/06-lab-complete
  ⏳ Kiểm tra tĩnh: file, Dockerfile, compose, config, code...
  ⏳ Chuẩn bị Redis cho bài test stateless...
  ⏳ Khởi động agent: uvicorn app.main:app --workers 2 (Redis: container redis:7-alpine tạm thời)
  ⏳ Restart agent để kiểm tra stateless...
  ⏳ Kiểm tra readiness khi Redis mất kết nối...
  ⏳ Kiểm tra cost guard (budget ≈ 0)...
  ⏳ Kiểm tra graceful shutdown (SIGTERM)...
  ⏳ Build Docker image prod-check:9ee514e3 (Docker 29.7.2) — lần đầu có thể mất vài phút...

================================================================
  Production Readiness Check — Day 14 Lab
================================================================

✅ 1. Dockerfile (multi-stage, < 500 MB)
     ✅ Dockerfile tồn tại
     ✅ requirements.txt tồn tại
     ✅ Multi-stage build (≥ 2 lệnh FROM)
     ✅ Base image gọn (slim / alpine / distroless) — stage cuối dùng python:3.11-slim
     ✅ Chạy bằng user non-root
     ✅ Có HEALTHCHECK
     ✅ Docker: build image thành công — 3s
     ✅ Docker: image < 500 MB — 63 MB
     ✅ Docker: container chạy được, GET /health → 200

✅ 2. docker-compose.yml (agent + redis)
     ✅ docker-compose.yml tồn tại
     ✅ Có service agent (build từ Dockerfile) + redis — services: agent, redis — đọc bằng docker compose config
     ✅ Service agent kết nối redis (REDIS_URL + depends_on)

✅ 3. .dockerignore
     ✅ .dockerignore tồn tại và có nội dung
     ✅ .dockerignore loại trừ .env (secrets)
     ✅ .dockerignore loại trừ __pycache__, venv

✅ 4. Health check endpoint (GET /health)
     ✅ Code có route /health
     ✅ Khi chạy: GET /health → 200 — uvicorn --workers 2

✅ 5. Readiness endpoint (GET /ready)
     ✅ Code có route /ready
     ✅ Khi chạy: GET /ready → 200
     ✅ Khi chạy: Redis mất kết nối → /ready 503 (còn /health vẫn 200)

✅ 6. API Key authentication
     ✅ Code đọc header X-API-Key
     ✅ Khi chạy: thiếu / sai API key → 401
     ✅ Khi chạy: API key đúng → 200

✅ 7. Rate limiting
     ✅ Code trả HTTP 429 khi vượt giới hạn
     ✅ Khi chạy: vượt giới hạn → 429 — 429 sau 5 request thành công (RATE_LIMIT_PER_MINUTE=5)
     ✅ Khi chạy: state nằm trong Redis — restart agent vẫn bị 429

✅ 8. Cost guard
     ✅ Code trả HTTP 402 khi hết budget
     ✅ Khi chạy: hết budget → 402 — 402 ở request thứ 1

✅ 9. Config từ environment variables
     ✅ app/config.py đọc biến môi trường
     ✅ .env.example liệt kê đủ biến cấu hình
     ✅ .env nằm trong .gitignore
     ✅ Không hard-code secret trong code
     ✅ Khi chạy: agent dùng AGENT_API_KEY và RATE_LIMIT_PER_MINUTE từ env

✅ 10. Structured logging
     ✅ Code ghi log dạng JSON
     ✅ Khi chạy: mọi dòng log của app là JSON hợp lệ — 12 dòng JSON

✅ 11. Graceful shutdown
     ✅ Code xử lý SIGTERM / lifespan shutdown
     ✅ Khi chạy: SIGTERM lúc đang có request → request vẫn 200, process tự thoát — exit code 0
     ✅ Docker: `docker stop` tắt êm (exit code 0, < 10s) — exit code 0, 0.7s

✅ 12. Public URL ready (Railway / Render config)
     ✅ Có railway.toml hoặc render.yaml (không chỉ toàn comment)
     ✅ railway.toml: builder + healthcheckPath = "/health"
     ✅ App lắng nghe theo biến PORT do platform cấp

================================================================
  📋 Checklist Deliverable
     ✅ Dockerfile (multi-stage, < 500 MB)
     ✅ docker-compose.yml (agent + redis)
     ✅ .dockerignore
     ✅ Health check endpoint (GET /health)
     ✅ Readiness endpoint (GET /ready)
     ✅ API Key authentication
     ✅ Rate limiting
     ✅ Cost guard
     ✅ Config từ environment variables
     ✅ Structured logging
     ✅ Graceful shutdown
     ✅ Public URL ready (Railway / Render config)
----------------------------------------------------------------
  Result: 12/12 tiêu chí đạt · 41/41 checks passed
  🎉 PASS 12/12 — PRODUCTION READY! Deploy nào!
================================================================
```


## AI log

- **Part 1–5.** Tôi dùng AI để đọc yêu cầu K5, đối chiếu câu trả lời với mã mẫu, rà số đo Docker và làm rõ các phần API key, JWT, rate limit, cost guard và scaling. 
- **Part 6 và Railway.** AI hỗ trợ viết bản triển khai đầu của Part 6, gỡ lỗi và đối chiếu các tiêu chí chấm. Tôi tự chạy script chấm gốc trên Linux qua Docker Desktop và lưu kết quả `PASS 12/12`. Tôi trực tiếp deploy agent lên Railway, cấu hình kết nối Redis, chạy bốn lệnh kiểm tra HTTPS và chụp ba ảnh triển khai.
- **Part 7.** AI hỗ trợ bổ sung histogram độ dài câu hỏi, hai mục trong knowledge base và cấu hình Python để container observability khởi động. AI hỗ trợ chạy benchmark và eval trên máy lab, đối chiếu báo cáo với JSON, CSV, metrics và log. Tôi kiểm tra các màn hình và tự chụp bốn ảnh Grafana, Jaeger và Prometheus.
