# Benchmark & Observability Report — Day 14

**Họ tên:** Lê Nguyễn Anh Khôi  
**Ngày chạy:** 26/11/2026 (benchmark local) và 27/11/2026 (metrics, eval, observability và benchmark scaling).  
**Môi trường:** Windows, Python 3.11 trong .venv và Docker Desktop với Linux containers.

## 1. SLO của agent

| SLI | SLO | Lý do |
|---|---|---|
| p95 latency /ask | ≤ 500 ms | Theo dõi nhóm request chậm khi tải tăng |
| Error rate /ask | ≤ 2% | Giới hạn tỷ lệ request trả lỗi |
| Accuracy trên golden dataset | 100% cho v2 sau sửa | Quality gate cuối của bài lab |

## 2. Benchmark hiệu năng

### 2.0 Đọc metrics của agent (Exercise 7.1)

Gửi một câu hỏi 40 ký tự vào v2, rồi gửi hai request GET tới hai đường dẫn không tồn tại. Trích output từ `/metrics` của v2.

```text
http_requests_total{method="POST",route="/ask",status="200"} 1.0
http_requests_total{method="GET",route="unmatched",status="404"} 2.0
agent_in_flight_requests 0.0
agent_question_length_chars_bucket{le="50.0"} 1.0
agent_question_length_chars_count 1.0
agent_question_length_chars_sum 40.0
```

- **Counter** `http_requests_total` tăng khi có request mới, phân theo method, route và status.
- **Gauge** `agent_in_flight_requests` tăng khi bắt đầu xử lý và giảm khi xử lý xong. Lúc đọc metrics, không còn request nào đang xử lý.
- **Histogram** `agent_question_length_chars` ghi độ dài câu hỏi trước khi gọi LLM. Bucket `le="50.0"` có một mẫu dài tối đa 50 ký tự. `_count` là số mẫu, còn `_sum` là tổng độ dài tính bằng ký tự.

Middleware dùng mẫu `route.path` để mọi URL thuộc cùng route dùng chung chuỗi thời gian. Request tới đường dẫn lạ được gom vào `unmatched`. Dùng URL thật làm label sẽ tạo thêm chuỗi cho mỗi đường dẫn khác nhau mà bot quét, tăng bộ nhớ và dữ liệu Prometheus phải lưu. Histogram cũng dùng các bucket cố định để giữ số chuỗi ổn định khi độ dài câu hỏi thay đổi.

### 2.1 Concurrency và latency

Mỗi lượt dùng 300 request. v2 chạy với slow rate 3% và error rate 1% mô phỏng.

| Concurrency | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Error rate | SLO |
|---:|---:|---:|---:|---:|---:|---|
| 1 | 4.58 | 192.7 | 223.3 | 1695.5 | 0.67% | PASS |
| 10 | 36.26 | 187.7 | 232.6 | 1700.0 | 2.00% | PASS |
| 50 | 42.83 | 391.0 | 3167.7 | 5088.8 | 2.33% | FAIL |
| 100 | 46.67 | 1038.6 | 5383.0 | 5611.3 | 2.67% | FAIL |


Thông lượng tăng mạnh từ concurrency 1 đến 10 rồi tăng chậm, trong khi p95 tăng mạnh ở mức 50 và 100. Kết quả phù hợp với việc nhiều request phải chờ lâu hơn khi tải đồng thời tiến gần giới hạn xử lý của hệ thống local. Ở hai mức đó, cả p95 và tỷ lệ lỗi đều vượt SLO. Các lượt này đo toàn bộ đường đi qua client, máy chủ và mock LLM trên máy local.

### 2.2 Tail latency

Giữ 300 request và concurrency 20, khởi động lại v2 cho từng slow rate.

| MOCK_SLOW_RATE | Avg (ms) | p95 (ms) | p99 (ms) |
|---:|---:|---:|---:|
| 0 | 199.8 | 247.9 | 264.0 |
| 0.03 | 214.2 | 228.4 | 1677.9 |
| 0.1 | 341.9 | 1698.1 | 1713.3 |


p50, p95 và p99 lần lượt là các mốc latency mà khoảng 50%, 95% và 99% request hoàn thành trong thời gian đó. Khi slow rate từ 0 lên 3%, trung bình tăng từ 199.8 lên 214.2 ms vì phần lớn request vẫn nhanh, còn p99 tăng từ 264.0 lên 1677.9 ms. Tại 10%, nhóm request chậm đủ lớn để đẩy cả p95 lên. Dùng SLO `p95 ≤ 500 ms` để giới hạn latency của phần lớn request và theo dõi thêm p99 để phát hiện nhóm chậm nhất.

## 3. Benchmark chất lượng

Các lượt eval dùng MOCK_ERROR_RATE=0 để tách chất lượng câu trả lời khỏi lỗi mô phỏng.

| Chỉ số | v1 | v2 ban đầu | v2 sau sửa |
|---|---:|---:|---:|
| Accuracy | 4.35% | 91.30% | 100.00% |
| Avg tokens / câu | 58.0 | 109.3 | 112.3 |
| Tổng cost (USD) | 0.000417 | 0.000764 | 0.000779 |
| Cost / câu đúng (USD) | 0.00041715 | 0.00003639 | 0.00003387 |
| p95 latency trong eval (ms) | 195.5 | 213.1 | 217.5 |
| Quality gate | FAIL | PASS | PASS |


| ID câu sai ở v2 | Keyword bị thiếu | Thay đổi trong knowledge base |
|---|---|---|
| security-02 | token, hết hạn, chữ ký | Thêm mục giải thích API key và JWT |
| scaling-03 | cpu, memory, custom metrics | Thêm mục giải thích chỉ số mà Kubernetes HPA dùng để scale pod |

Retrieval thêm context vào prompt nên v2 dùng nhiều token hơn. Trong lượt eval, p95 của v2 sau sửa cao hơn v1 22.0 ms. Chi phí trên mỗi câu đúng lấy tổng chi phí chia cho số câu đúng, nên phản ánh cả chi phí lẫn chất lượng. V2 sau sửa đạt 23/23, không có regression so với baseline v2, và chi phí trên mỗi câu đúng thấp hơn v1 khoảng 12.3 lần. Accuracy được đo bằng keyword trên bộ 23 câu.

### Quality gate trong CI

Lượt chạy v1 với baseline v2 trả exit code 1. Job PR có thể khởi động v2 với MOCK_ERROR_RATE=0, đợi /health và chạy eval với baseline đã được duyệt.

```bash
python eval/run_eval.py --url http://127.0.0.1:8002 --min-accuracy 0.85 --baseline ../../../reports/eval_v2_fixed.json
```

Exit code 1 làm job thất bại khi accuracy dưới ngưỡng hoặc có regression. Đặt job thành required status check để chặn merge.

## 4. Observability stack

### 4.1 Grafana

[Grafana lúc có tải](screenshots/grafana-dashboard.png)

Locust chạy với 30 user và ramp 5 user/s qua Nginx tới hai instance. Tại 00:46:41 ngày 27/11/2026 (GMT+7), các panel Golden Signals ghi nhận **traffic 18.38 req/s**, **error rate 0.49%**, **p95 295.9 ms** và **8 request đang xử lý**. Traffic, error rate và p95 dùng cửa sổ Prometheus 1 phút. Số request đang xử lý được lấy tại lần scrape gần nhất.

- **Latency** của `POST /ask` có avg **244.8 ms** và p95 **295.9 ms**. Khoảng cách cho thấy các request ở đuôi phân bố mất nhiều thời gian hơn một request trung bình.
- **Phân tải** gần đều giữa hai instance trong cửa sổ đo, với `172.24.0.4:8000` đạt 9.16 req/s, `172.24.0.6:8000` đạt 9.22 req/s.
- **Token** đạt 1368.72 input token/s và 725.43 output token/s. V2 đưa câu hỏi và context từ retrieval vào prompt, còn output chỉ gồm phần sinh câu trả lời. Panel `Tokens/s` xếp chồng hai chuỗi, nên đường trên cùng thể hiện tổng input và output.
- **Endpoint metrics** trả HTTP `404` qua Nginx. Cấu hình proxy chặn `/metrics` ở cổng public và Prometheus scrape thẳng từng agent qua mạng nội bộ.

### 4.2 Alerts và chaos

`promtool test rules` trả `SUCCESS`.

[Hai alert cùng firing](screenshots/prometheus-alert-firing.png)

| Thay đổi | Alert | Thời gian từ lúc áp dụng | Panel |
|---|---|---:|---|
| `MOCK_ERROR_RATE=0.2` | `AgentHighErrorRate` | 99.1 s | Error rate |
| `MOCK_SLOW_RATE=0.3` | `AgentHighLatencyP95` | 155.2 s | Latency p95 |

Hai lỗi mô phỏng được bật cùng lượt để quan sát hai alert cùng firing. Rule lỗi yêu cầu tỷ lệ HTTP 5xx vượt 5% trong 1 phút. Rule latency yêu cầu p95 vượt 1 giây trong 2 phút. Thời gian trong bảng tính từ lúc chạy lệnh áp dụng cấu hình, gồm cả thời gian tạo lại agent, Prometheus scrape và khoảng `for` của rule. Ảnh Prometheus được chụp khi chạy lại tải với cùng cấu hình lỗi và độ chậm. Ngưỡng alert của stack dùng để phát hiện sự cố kéo dài. SLO ở mục 1 dùng để đánh giá từng lượt benchmark.

Khi đổi sang v1, tốc độ và tỷ lệ lỗi HTTP vẫn có thể đạt ngưỡng dù câu trả lời kém hơn. Chạy eval định kỳ với bộ câu hỏi đại diện và so với baseline để cảnh báo khi accuracy giảm hoặc câu từng đúng bị sai. Có thể chạy cùng phép kiểm trước khi merge hoặc deploy.

### 4.3 Debug bằng trace

- [Trace chậm](screenshots/jaeger-slow-trace.png) có `trace_id` `1e926b5242dd18ce986e78f69515b4f9`, tổng 1720.07 ms. Span `chat mock-llm-small` chiếm 1697.93 ms (98.7%). Đây là bước chiếm nhiều thời gian nhất trong các bước xử lý bên trong request.

```json
{"ts": "2026-11-26T17:47:40.061958+00:00", "level": "INFO", "service": "observable-agent", "instance": "3f69d1ddd2ab", "event": "llm_call", "trace_id": "1e926b5242dd18ce986e78f69515b4f9", "span_id": "0bcda13bff281f5c", "request_id": "8309aee8d8fb", "model": "mock-llm-small", "agent_version": "v2", "input_tokens": 95, "output_tokens": 55, "cost_usd": 4.7e-05, "llm_ms": 1698.4}
```

- [Trace lỗi](screenshots/jaeger-error-trace.png) có `trace_id` `d190ee601ba0c6776ddc5d67abe91172`, tổng 98.93 ms. Span `chat mock-llm-small` chiếm 79.33 ms (80.2%). Span có trạng thái lỗi và event `exception` ghi HTTP 503 của upstream LLM mock.

```json
{"ts": "2026-11-26T17:47:10.259864+00:00", "level": "INFO", "service": "observable-agent", "instance": "3f69d1ddd2ab", "event": "llm_error", "trace_id": "d190ee601ba0c6776ddc5d67abe91172", "span_id": "f75e7e8f9efa69dc", "request_id": "83acd6276a1d", "error": "Upstream LLM error: 503 Service Unavailable (mock)"}
```

## 5. Benchmark scaling

Locust chạy headless qua Nginx với 100 user, ramp 10 user/s và 2 phút mỗi lượt. Dùng `docker compose run --rm --no-deps locust` để giữ số replica đã đặt. Trong từng lượt, Docker và Prometheus đều ghi nhận đúng số instance ở trạng thái sẵn sàng. Ở lượt scale 3, cả ba instance đều nhận request `/ask`. Các số lấy từ hàng `POST /ask` trong hai CSV. Error rate bằng số request lỗi chia cho tổng số request.

| Số instance | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Failures | Error rate |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 59.14 | 190 | 410 | 1700 | 78 | 1.11% |
| 3 | 59.88 | 190 | 230 | 1700 | 72 | 1.01% |

Thêm replica giúp giảm p95 khoảng 43.9% trong lượt đo này. Kết quả phù hợp với việc tải được chia cho nhiều tiến trình và request chờ ít hơn khi có tải đồng thời. RPS thay đổi dưới 5% khi giữ nguyên số user và khoảng nghỉ giữa các lượt hỏi. Ở 3 instance, p99 vẫn ở 1700 ms. Trace ở mục 4.3 cho thấy các request chậm riêng lẻ có thể dành phần lớn thời gian ở bước gọi LLM mô phỏng.

## 6. Kết luận

1. p95 và p99 cho biết trải nghiệm chậm mà giá trị trung bình dễ làm mờ.
2. Cost trên một câu đúng cho thấy rõ hơn lợi ích của retrieval.
3. Ghép metrics, traces và logs giúp khoanh vùng bước chậm và kiểm tra từng request.

Một triển khai thực tế có thể thêm SLI từ tầng Nginx cho 502/504 và quality gate cho câu trả lời.
