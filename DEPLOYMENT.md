# Deployment Information

## Public URL

https://day14-agent-production-ab73daf0.up.railway.app

## Platform

Railway

## Test Commands

### Health Check

Dùng URL public trong BASE và key Railway trong biến AGENT_API_KEY của terminal.

```text
PS D:\AI\lab14> $base = 'https://day14-agent-production-ab73daf0.up.railway.app'
PS D:\AI\lab14> Write-Host $base
https://day14-agent-production-ab73daf0.up.railway.app
PS D:\AI\lab14> $body = '{"question":"Hello"}'  
PS D:\AI\lab14> $key = [System.Net.NetworkCredential]::new('', (Read-Host 'AGENT_API_KEY' -AsSecureString)).Password
AGENT_API_KEY: *************
PS D:\AI\lab14> curl.exe -sS -o NUL -w '/health -> %{http_code}\n' "$base/health"
/health -> 200
PS D:\AI\lab14> curl.exe -sS -o NUL -w '/ready -> %{http_code}\n' "$base/ready"
/ready -> 200
```
### API Test (with authentication)
```text
PS D:\AI\lab14> $body | curl.exe -sS -o NUL -w '/ask thieu key -> %{http_code}\n' -H 'Content-Type: application/json' --data-binary '@-' "$base/ask"
/ask thieu key -> 401
PS D:\AI\lab14> $body | curl.exe -sS -o NUL -w '/ask co key -> %{http_code}\n' -H 'Content-Type: application/json' -H "X-API-Key: $key" --data-binary '@-' "$base/ask"
/ask co key -> 200
```
## Environment Variables Set
- AGENT_API_KEY
- ENVIRONMENT
- REDIS_URL

## Screenshots
- [Deployment dashboard](screenshots/dashboard.png)
- [Service running](screenshots/running.png)
- [Test results](screenshots/test.png)