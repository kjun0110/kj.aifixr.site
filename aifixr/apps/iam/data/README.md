# IAM 데이터 시드 (`data/`)

Alembic 마이그레이션과 **별도**로, 개발·스테이징용 **수동 SQL**을 둡니다.  
운영 DB에는 팀 절차에 따라 적용 여부를 결정하세요.

---

## 포함 파일

| 파일 | 설명 |
|------|------|
| `seed_opr_dev_logins.sql` | 원청(Opr) 테스트 계정 1명 — 구매팀(`purchase`). 상단 주석에 평문 비밀번호·해시 재생성 방법 있음 |

---

## 사전 조건

1. PostgreSQL에 **`users`**, **`opr_profiles`** 테이블이 이미 존재할 것 (`alembic upgrade head` 등).
2. 클라이언트: **`psql`** 설치 또는 DBeaver / pgAdmin 등에서 동일 SQL 실행 가능.
3. 연결 문자열: **`psql`은 `postgresql://...` 형식**을 사용합니다.  
   `.env`의 `DATABASE_URL`이 `postgresql+asyncpg://` 이면 **`+asyncpg`만 빼고** 쓰거나, 호스트·DB명·유저·비번으로 직접 조합하세요.

---

## 실행 방법

### 1) 터미널 — Bash / macOS / Linux

저장소에서 **KJ 프로젝트 루트**(`kj/` 폴더, `main.py` 있는 곳)를 기준으로:

```bash
export DATABASE_URL="postgresql://USER:PASSWORD@HOST:5432/DBNAME"
psql "$DATABASE_URL" -f aifixr/apps/iam/data/seed_opr_dev_logins.sql
```

상위 `kj_work` 에서 `kj` 를 가리키려면:

```bash
psql "$DATABASE_URL" -f kj/aifixr/apps/iam/data/seed_opr_dev_logins.sql
```

(`-f` 경로는 **현재 작업 디렉터리** 기준입니다.)

### 2) 터미널 — Windows PowerShell

```powershell
$env:DATABASE_URL = "postgresql://USER:PASSWORD@HOST:5432/DBNAME"
cd "C:\경로\kj_work\kj"
psql $env:DATABASE_URL -f "aifixr\apps\iam\data\seed_opr_dev_logins.sql"
```

`psql`이 PATH에 없으면 PostgreSQL 설치 경로의 `bin\psql.exe` 전체 경로를 사용합니다.

### 3) GUI

파일 내용을 복사해 DBeaver / pgAdmin **Query** 창에 붙여넣고, 대상 DB에 연결한 뒤 실행합니다.

---

## 실패할 때

| 증상 | 조치 |
|------|------|
| `relation "users" does not exist` | 마이그레이션 미적용 — `alembic upgrade head` |
| `duplicate key` / `unique` (login_id 등) | 이미 동일 계정 존재 — 해당 `users` / `opr_profiles` 행 삭제 후 재실행 또는 SQL 수정 |
| `psql: could not connect` | URL·방화벽·SSL 옵션(`?sslmode=require`) 확인 |
| 비밀번호 로그인 불가 (앱에서) | 시드의 `password_hash`는 **bcrypt**입니다. 로그인 API가 `passlib` `bcrypt.verify` 와 맞는지 확인 |

---

## bcrypt 해시 다시 만들기

평문 비밀번호를 바꾼 뒤 SQL에 넣을 해시:

```bash
cd kj
python -c "from passlib.hash import bcrypt; print(bcrypt.hash('새비밀번호'))"
```

나온 문자열로 `seed_opr_dev_logins.sql` 안의 `password_hash` 값을 교체합니다.

---

## 보안

- 이 폴더의 시드는 **개발용** 전제입니다.
- **운영**에 동일 평문 비밀번호를 쓰지 마세요. 필요 시 별도 시크릿·정책으로 계정을 만드세요.
