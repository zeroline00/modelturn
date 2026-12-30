# modelturn

**컴퓨터 한 대의 메모리를 차례로 쓰게 합니다.** 이미지 생성은 혼자, 로컬 LLM 호출은 함께 실행합니다.

[English](README.md)

맥은 GPU와 CPU가 같은 메모리를 씁니다. 메모리를 대부분 차지하는 이미지 생성기와 Ollama에 올라간
LLM이 동시에 시작하면 스왑이 일어납니다. `modelturn`은 둘이 순서를 지키게 합니다. 서버가 아니라
작은 파일 잠금입니다.

```bash
modelturn run --exclusive -- mflux-generate-z-image-turbo --prompt "a lighthouse"   # 혼자 실행
modelturn run --shared -- python summarize.py                         # 다른 공유 작업과 함께
modelturn status                                                      # 실행·대기 목록
```

## 설치

```bash
uv tool install git+https://github.com/zeroline00/modelturn
```

Python 3.10 이상, 의존성 없음. macOS·Linux (`flock` 사용, Windows 미지원).

## 동작

- 공유 작업은 여럿이 함께, 단독 작업은 혼자 실행합니다.
- **단독 작업이 기다리면 새 공유 작업은 물러섭니다.** 그러지 않으면 짧은 LLM 호출이 계속 이어져
  이미지 작업이 영영 시작하지 못할 수 있습니다.
- 모든 표시는 `flock`이라 프로세스가 죽으면 커널이 풀어 줍니다. 지울 pid 파일이 없습니다.
- `modelturn`만 강제 종료해도, 실행한 명령이 끝날 때까지 잠금이 유지됩니다.

`--wait 초`(기본 900, `0`은 한 번만 시도), `--label 이름`, `--dir 경로`(기본 `$MODELTURN_DIR` 또는
`~/.cache/modelturn`)를 쓸 수 있습니다. 종료 코드는 명령의 것을 그대로 돌려주며, 시간 초과는 `75`,
명령 없음은 `127`, 실행 불가는 `126`입니다. 파이썬에서는 `with turn(exclusive=True):`로 씁니다.

## 한계

- `modelturn`을 거치지 않는 프로그램은 막지 못합니다.
- 메모리를 측정하지 않습니다. 어떤 작업이 단독인지는 직접 정합니다.
- 잠금을 중첩하지 마세요. 시간 초과까지 서로 기다릴 수 있습니다.
- 단독 작업이 계속 이어지면 공유 작업이 밀리고, 단독 작업끼리의 순서는 정해져 있지 않습니다.
- 모델 내리기는 직접 해야 합니다.

## 비슷한 도구

[ramroom](https://github.com/mcpware/ramroom)은 작업마다 필요한 메모리 양을 예약해, 들어갈 수 있으면
함께 실행합니다. 메모리 양으로 조절하려면 그쪽이 맞습니다. `modelturn`은 메모리를 재지 않고, 작업을
단독·공유로 표시하며 기다리는 단독 작업을 먼저 보냅니다.

## 배경

24GB 맥 한 대에서 이전 버전을 쓰고 있습니다. 기록 첫 3일 반 동안 10,696번 중 5초 넘게 기다린 것이
17번(평균 91초, 최대 301초), 시간 초과가 1번이었습니다. 이 패키지의 성능 시험 결과는 아닙니다.

## 라이선스

MIT
