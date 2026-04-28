# Email API / 구현 위치 결정 (EMAIL_API_WHERE)

초대 메일을 **실제로 발송**하려면 아래 **둘 중 하나**를 택해 구현·연동을 마쳐야 한다.  
(현재 `v1/spokes/services/email`의 Gmail 경로는 **스텁**이며, `.env`에 og와 동일한 변수만 넣어도 **자동 연결되지 않는다**.)

---

## 1. 현재 상태 (요약)

| 위치 | 내용 |
|------|------|
| **kj** | `INVITATION_MAIL_PROVIDER`: `logging`(기본) / `gmail`(실 Gmail) / `smtp`(shared SMTP). 실 구현: `kj/aifixr/shared/email/` (`GmailMailer`, `SmtpMailer`, `get_mailer`). |
| **og** | `og/aifixr/shared/email/` — KJ와 **동일 패턴**의 원본; KJ는 og 의존 없이 동일 로직을 `kj/aifixr/shared/email`에 두었음. |

---

## 2. 결정해야 할 옵션

### A. og의 `shared/email`을 kj에서 사용

- kj 런타임에서 `aifixr.shared.email.get_mailer()`(또는 동일 모듈)를 **import 가능하도록** 패키지 경로·배포 산출물을 맞춘다.
- 초대 도메인(`invitation_domain_service`)은 기존처럼 “제목/본문/수신자”만 넘기고, **메일 전송만 og와 동일 팩토리**로 통일.
- **Alembic**: kj는 계속 **kj DB + kj `alembic/versions`** 만 사용. Python으로 메일 모듈만 가져온다고 Alembic이 합쳐지지 않는다. (같은 DB에 og/kj 마이그레이션을 동시에 주인처럼 쓰는 경우만 운영상 주의.)

### B. kj 안에서 `GmailInvitationEmailSender`를 og `gmail_mailer.py` 수준으로 구현 ✅ (반영됨)

- **`kj/aifixr/shared/email/gmail_mailer.py`** + **`gmail_invitation_sender.py`** 가 `GmailMailer`에 위임.
- `INVITATION_MAIL_PROVIDER=gmail` + `GOOGLE_*` 환경 변수로 OAuth refresh + `gmail.send` 발송.

**팀에서 하나를 선택한 뒤**, `INVITATION_API.md`의 환경 변수 절과 배포 Secret 정책을 이 문서와 맞춰 갱신하면 된다.

---

## 3. 옵션 B(kj 쪽으로 끌고 와 구현) 시 `.env` / 설정

### 3.1 패턴 ① — og와 동일: “서버에 저장한 Refresh Token + 고정 발신자”

**KJ** `kj/aifixr/shared/email/gmail_mailer.py` 는 **`GOOGLE_SENDER_EMAIL` 을 생략 가능**하다.  
비어 있으면 **`users.getProfile(userId="me")`** 로 OAuth 연동 계정의 `emailAddress` 를 From 으로 쓴다.  
명시하면 그 값이 우선(별칭·고정 발신 등). **`GOOGLE_SENDER_NAME`** 은 표시 이름(기본 `KJ`).

```env
# Gmail API (OAuth 클라이언트 + refresh token, 스코프: gmail.send)
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
GOOGLE_REFRESH_TOKEN=
GOOGLE_SENDER_EMAIL=   # KJ: 선택 — 비우면 getProfile 로 연동 계정 주소 사용
GOOGLE_SENDER_NAME=    # 선택(표시 이름)
```

- **비밀 값**은 Git에 커밋하지 말고, 로컬 `.env` / AWS Parameter Store·Secrets Manager 등에만 둔다.
- Python 의존성: `google-auth`, `google-api-python-client` 등(og와 동일 계열) — `kj/requirements.txt`에 추가 필요.

### 3.2 패턴 ② — 게이트웨이·OAuth 중심 (질문하신 방향)

**아이디어:** “발신자 이메일/이름을 `.env`에 두지 않고, OAuth로 연동된 **그 구글 계정**이 곧 발신자”로 두는 방식.

- Gmail API로 보낼 때도 MIME 헤더에 **`From` 은 반드시 필요**하지만, 값은 **UserInfo API 등으로 받은 `email` / `name`** 으로 채우면 되므로, **`GOOGLE_SENDER_EMAIL` / `GOOGLE_SENDER_NAME` 을 env에 두지 않아도 된다**는 설계는 가능하다.
- 다만 그 경우에도 보통 **`GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET`** 과, 메일 발송용으로는 **`gmail.send` 스코프로 발급·보관한 refresh token**(또는 그에 상응하는 토큰 저장소)은 **어딘가에** 필요하다. (로그인용 토큰과 동일하다고 가정하면 안 됨.)

**현재 게이트웨이 OAuth** (`api.aifixr.site/gateway/.../oauthservice/google`)는 **구글 로그인** 흐름으로, 스코프가 **`profile email`** 이고, 응답은 **앱용 JWT** 중심이다.  
즉 **지금 코드만으로는 “초대 메일용 Gmail API 호출”과 직결되어 있지 않다.** 메일까지 한 줄로 물리려면 예를 들어:

- 로그인/별도 화면에서 **`https://www.googleapis.com/auth/gmail.send`**(및 필요 시 offline)까지 받고,
- **구글 refresh token(또는 게이트웨이가 대신 보관)** 을 메일 발송에 쓰게 하거나,
- **게이트웨이에 “메일 발송 API”** 를 두고 kj는 그 API만 호출

같은 **추가 설계**가 필요하다.

정리: **`GOOGLE_SENDER_*` 가 “OAuth만 쓰면 무조건 불필요”는 아니고**, “**고정 발신용 env**” vs “**연동 계정에서 조회한 주소로 From 설정**” 중 어떤 제품 정책인지에 따라 나뉜다. 후자면 env에서 뺄 수 있다.

---

초대 기능 **공통**(기존 kj 코드):

```env
# 메일 본문에 들어가는 초대 링크·가입 힌트 (발송 시 필수)
FRONTEND_BASE_URL=https://your-frontend.example

# 로컬 쿠키 Secure 등 (선택)
ENV=dev
```

구현 후 **팩토리 변수 이름**을 og와 맞출지 kj 전용을 유지할지에 따라 아래 중 하나를 택한다.

- og와 통일: `MAIL_PROVIDER=gmail` 만 보게 하고 `INVITATION_MAIL_PROVIDER`는 제거·별칭.
- kj 유지: `INVITATION_MAIL_PROVIDER=gmail` 일 때만 위 `GOOGLE_*` 를 읽도록 구현.

---

## 4. 옵션 A(og `get_mailer` 사용) 시 `.env`에 둘 값

og `mailer_factory.py` 기준.

**Gmail** (og `GmailSettings.from_env()` 기준 — 패턴 ①):

```env
MAIL_PROVIDER=gmail
GMAIL_CLIENT_ID=
GMAIL_CLIENT_SECRET=
GMAIL_REFRESH_TOKEN=
GMAIL_SENDER_EMAIL=   # og 구현상 필수
GMAIL_SENDER_NAME=    # 선택(표시 이름)
```

**SMTP(기본 분기):**

```env
MAIL_PROVIDER=smtp
SMTP_HOST=
SMTP_PORT=587
SMTP_TLS=true
SMTP_FROM=
SMTP_FROM_NAME=
# 선택
SMTP_USERNAME=
SMTP_PASSWORD=
```

초대 링크용:

```env
FRONTEND_BASE_URL=https://your-frontend.example
```

---

## 5. 참고 경로

| 설명 | 경로 |
|------|------|
| og 메일 팩토리 | `og/aifixr/shared/email/mailer_factory.py` |
| og Gmail 구현 | `og/aifixr/shared/email/gmail_mailer.py` |
| og SMTP | `og/aifixr/shared/email/smtp_mailer.py` |
| kj 초대 메일 팩토리 | `kj/aifixr/apps/invitation/v1/spokes/services/email/invitation_email_sender.py` |
| kj 공유 메일 (Gmail/SMTP) | `kj/aifixr/shared/email/` (`gmail_mailer.py`, `smtp_mailer.py`, `mailer_factory.py`) |
| kj 초대 Gmail 어댑터 | `kj/aifixr/apps/invitation/v1/spokes/services/email/gmail_invitation_sender.py` |
| 게이트웨이 Google OAuth (로그인) | `api.aifixr.site/gateway/src/main/java/site/aifixr/api/oauthservice/google/` |

---

## 6. 결정 기록 (팀이 채우기)

- [ ] 선택: **A** shared 연동 / **B** kj 내 Gmail 구현  
- [ ] 결정일:  
- [ ] 비고:
