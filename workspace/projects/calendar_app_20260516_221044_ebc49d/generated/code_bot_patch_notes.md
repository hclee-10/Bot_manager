# Code Bot 후보 코드 생성 결과

## 정책
- mode: `auto`
- ai_enabled: `False`
- feature_profile: `{'calendar': True, 'event_crud': True, 'search': True, 'storage': True}`

## 사용자 요청
달력을 만들어줘

## 후보 파일 목록
- 원본: `workspace\projects\calendar_app_20260516_221044_ebc49d\main.py`
  - 스냅샷: `workspace\projects\calendar_app_20260516_221044_ebc49d\generated\original_snapshot\main.py`
  - 후보본: `workspace\projects\calendar_app_20260516_221044_ebc49d\generated\candidate\main.py`
  - 변경 여부: `True`
  - 생성 모드: `template`
- 원본: `workspace\projects\calendar_app_20260516_221044_ebc49d\calendar_app\__init__.py`
  - 스냅샷: `workspace\projects\calendar_app_20260516_221044_ebc49d\generated\original_snapshot\calendar_app\__init__.py`
  - 후보본: `workspace\projects\calendar_app_20260516_221044_ebc49d\generated\candidate\calendar_app\__init__.py`
  - 변경 여부: `True`
  - 생성 모드: `template`
- 원본: `workspace\projects\calendar_app_20260516_221044_ebc49d\calendar_app\models.py`
  - 스냅샷: `workspace\projects\calendar_app_20260516_221044_ebc49d\generated\original_snapshot\calendar_app\models.py`
  - 후보본: `workspace\projects\calendar_app_20260516_221044_ebc49d\generated\candidate\calendar_app\models.py`
  - 변경 여부: `True`
  - 생성 모드: `template`
- 원본: `workspace\projects\calendar_app_20260516_221044_ebc49d\calendar_app\storage.py`
  - 스냅샷: `workspace\projects\calendar_app_20260516_221044_ebc49d\generated\original_snapshot\calendar_app\storage.py`
  - 후보본: `workspace\projects\calendar_app_20260516_221044_ebc49d\generated\candidate\calendar_app\storage.py`
  - 변경 여부: `True`
  - 생성 모드: `template`
- 원본: `workspace\projects\calendar_app_20260516_221044_ebc49d\calendar_app\ui.py`
  - 스냅샷: `workspace\projects\calendar_app_20260516_221044_ebc49d\generated\original_snapshot\calendar_app\ui.py`
  - 후보본: `workspace\projects\calendar_app_20260516_221044_ebc49d\generated\candidate\calendar_app\ui.py`
  - 변경 여부: `True`
  - 생성 모드: `template`

## 적용 방식
- 후보 파일은 프로젝트별 generated/candidate에 저장됩니다.
- Run Bot은 root main.py를 실행하므로 기능 추가 시 main.py도 함께 갱신합니다.
- 일정 추가/검색 요청은 템플릿 모드에서도 기능 포함 후보 코드를 생성합니다.