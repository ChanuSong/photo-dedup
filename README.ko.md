# photo-dedup

[English overview](README.md)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)

OneDrive에 있는 중복 사진을 찾아서 정리하는 도구입니다.

**무엇을 하나요?**
- 똑같은 사진 찾기 (파일 내용이 완전히 동일한 경우)
- 비슷한 사진 찾기 (크기가 다르거나 약간 편집된 경우)
- 중복 사진을 `_Duplicates` 폴더로 이동 (원본은 그대로!)

---

## 사전 준비: Azure 앱 만들기

이 도구가 OneDrive에 접근하려면 "Azure 앱"이라는 것을 만들어야 합니다.
한 번만 하면 되고, 무료입니다.

### 단계별 가이드

**1단계: Azure에 로그인**

[https://portal.azure.com](https://portal.azure.com)에 접속해서 Microsoft 계정으로 로그인하세요.

**2단계: 앱 등록 페이지로 이동**

상단 검색창에 `앱 등록`을 입력하고 클릭하세요.

**3단계: 새 앱 만들기**

- **"새 등록"** 버튼을 클릭합니다.
- **이름**: 아무거나 입력 (예: `photo-dedup`)
- **계정 유형**: "개인 Microsoft 계정만" 선택
- **리디렉션 URI**:
  - 왼쪽 드롭다운에서 "모바일 및 데스크톱 애플리케이션" 선택
  - 오른쪽에 아래 주소를 복사해서 붙여넣기:
    ```
    https://login.microsoftonline.com/common/oauth2/nativeclient
    ```
- **"등록"** 클릭

**4단계: 클라이언트 ID 복사**

등록이 끝나면 **개요** 페이지가 나옵니다.
**"애플리케이션(클라이언트) ID"** 라고 적힌 긴 문자열을 복사해두세요.
나중에 설정할 때 필요합니다.

> 예시: `a1b2c3d4-e5f6-7890-abcd-ef1234567890`

**5단계: 권한 추가**

왼쪽 메뉴에서 **"API 권한"** 클릭 → **"권한 추가"** 클릭

- **Microsoft Graph** 선택
- **"위임된 권한"** 선택
- 검색해서 아래 두 개를 체크하고 추가:
  - `Files.ReadWrite.All` (파일 읽기/쓰기)
  - `User.Read` (사용자 정보 읽기)

이제 준비 완료!

---

## 설치

### macOS

터미널(Terminal.app)을 열고:

```bash
# 1. Python 3.10 이상이 설치되어 있는지 확인
python3 --version

# 2. 소스 코드 다운로드
git clone https://github.com/ChanuSong/photo-dedup.git
cd photo-dedup

# 3. 설치
pip3 install -e .
```

> macOS에서는 `python3`, `pip3`를 사용하세요.
> `python`이나 `pip`은 옛날 Python 2를 가리킬 수 있습니다.

### Windows

PowerShell 또는 명령 프롬프트를 열고:

```powershell
# 1. Python 3.10 이상이 설치되어 있는지 확인
python --version

# 2. 소스 코드 다운로드
git clone https://github.com/ChanuSong/photo-dedup.git
cd photo-dedup

# 3. 설치
pip install -e .
```

> Windows에서는 `python`, `pip`을 사용하세요.
> Python이 없으면 [python.org](https://www.python.org/downloads/)에서 설치하고,
> 설치할 때 **"Add Python to PATH"** 를 꼭 체크하세요.

---

## 사용법

### 처음 사용할 때: 초기 설정

```bash
photo-dedup init
```

질문에 답하면 설정이 자동 저장됩니다:
- 아까 복사한 **클라이언트 ID** 입력
- 스캔할 **OneDrive 폴더 이름** 입력 (예: `사진`)

설정 파일 저장 위치:

| OS | 경로 |
|---|---|
| macOS | `~/.photo-dedup/config.toml` |
| Windows | `C:\Users\사용자이름\.photo-dedup\config.toml` |

### 중복 사진 찾기

```bash
photo-dedup
```

처음 실행하면 브라우저가 열리고 Microsoft 로그인을 요청합니다.
로그인하면 자동으로 사진을 분석하고 중복을 보여줍니다.

### 미리보기만 하기 (파일 이동 안 함)

```bash
photo-dedup --dry-run
```

어떤 사진이 중복인지 확인만 하고, 실제로 옮기지는 않습니다.

### 로그아웃

```bash
photo-dedup logout
```

저장된 로그인 정보를 삭제합니다.

---

## 옵션 모음

| 옵션 | 설명 |
|------|------|
| `--client-id ID` | Azure 앱의 클라이언트 ID |
| `--folders 폴더1 폴더2` | 스캔할 OneDrive 폴더 (여러 개 가능) |
| `--dry-run` | 결과만 보여주고 파일은 안 옮김 |
| `--exact-only` | 완전히 똑같은 파일만 찾기 (비슷한 사진은 건너뜀) |
| `--trash-folder 이름` | 중복 파일을 옮길 폴더 이름 (기본: `_Duplicates`) |
| `--no-recursive` | 하위 폴더는 스캔 안 함 |
| `--verbose` | 자세한 로그 출력 |

---

## 어떻게 작동하나요?

```
1. OneDrive 폴더에서 사진 파일 목록을 가져옵니다
            ↓
2. 파일 크기가 같은 것끼리 묶습니다
            ↓
3. 같은 크기인 파일의 내용을 비교합니다 (SHA-256)
   → 내용이 같으면 "정확한 중복"
            ↓
4. 나머지 파일의 시각적 유사도를 비교합니다 (pHash)
   → 비슷하게 생겼으면 "유사 중복"
            ↓
5. 각 그룹에서 가장 오래된 사진을 원본으로 보존하고
   나머지를 _Duplicates 폴더로 이동합니다
```

---

## 설정 파일

`photo-dedup init`을 실행하면 설정 파일이 만들어집니다.
직접 편집해도 됩니다:

```toml
client_id = "a1b2c3d4-e5f6-7890-abcd-ef1234567890"
folders = ["사진", "Camera Roll"]
trash_folder = "_Duplicates"
phash_threshold = 10
```

> 명령어에서 직접 옵션을 주면 설정 파일보다 우선합니다.

---

## 문제가 생겼을 때

| 이런 에러가 나오면 | 이렇게 해보세요 |
|---|---|
| `Authentication failed` | `photo-dedup logout` 하고 다시 실행 |
| 클라이언트 ID를 모르겠음 | Azure Portal → 앱 등록 → 개요 페이지에서 확인 |
| `403` 에러 | Azure 앱에 `Files.ReadWrite.All` 권한을 추가했는지 확인 |
| 에러가 많이 나옴 | 깨진 이미지 때문일 수 있음. `--exact-only`로 먼저 실행해보기 |
| Windows에서 `photo-dedup` 명령이 안 됨 | Python 설치 시 "Add to PATH" 체크했는지 확인. 안 했으면 재설치 |
| macOS에서 `pip: command not found` | `pip` 대신 `pip3`을 사용하세요 |

---

## 개발자용

### macOS

```bash
pip3 install -e ".[dev]"
pytest tests/ -v
```

### Windows

```powershell
pip install -e ".[dev]"
pytest tests/ -v
```
