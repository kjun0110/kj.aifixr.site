# GitHub Secrets 설정 가이드

GitHub Actions CI/CD를 위해 다음 Secrets를 설정해야 합니다.

## 설정 방법

1. GitHub 저장소로 이동
2. **Settings** → **Secrets and variables** → **Actions** 클릭
3. **New repository secret** 버튼 클릭
4. 아래 각 Secret을 추가

---

## 필수 Secrets

### 1. EC2_SSH_KEY

**Name:** `EC2_SSH_KEY`

**Value:** `kj.pem` 파일의 전체 내용을 복사하여 붙여넣기

```
-----BEGIN RSA PRIVATE KEY-----
(전체 키 내용)
-----END RSA PRIVATE KEY-----
```

### 2. EC2_HOST

**Name:** `EC2_HOST`

**Value:**
```
ec2-43-202-111-163.ap-northeast-2.compute.amazonaws.com
```

### 3. ENV_FILE

**Name:** `ENV_FILE`

**Value:** 아래 내용을 복사하여 붙여넣기

```
#neondb database connection string
DATABASE_URL=postgresql://neondb_owner:npg_5HygYTxmUGw3@ep-nameless-unit-a1jvie9f-pooler.ap-southeast-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require

#upstash redis connection string
UPSTASH_REDIS_REST_URL="https://famous-fox-73248.upstash.io"
UPSTASH_REDIS_REST_TOKEN="gQAAAAAAAR4gAAIncDJkNGYzMjM1NDU4YzA0YWI1OTM2MjhmZWUyMzYwYjkxMXAyNzMyNDg"
```

---

## 확인 방법

모든 Secrets가 추가되면 다음과 같이 표시됩니다:

- ✅ EC2_SSH_KEY
- ✅ EC2_HOST
- ✅ ENV_FILE

## 다음 단계

1. EC2 초기 설정 완료 (README.md 참고)
2. 코드를 `main` 브랜치에 push
3. GitHub Actions가 자동으로 배포 시작

## 보안 주의사항

⚠️ **절대 Secrets 값을 코드에 직접 포함하지 마세요!**
- `.env` 파일은 `.gitignore`에 포함되어 있습니다
- `kj.pem` 파일도 `.gitignore`에 포함되어 있습니다
- 이 파일들은 GitHub에 업로드되지 않습니다
