# Cell requests / 세포 요청

If your model needed a calculation and no cell did it, ask for one. One sentence is enough, and you do not need stemseal installed.
모델에게 필요한 계산 세포가 없으면 요청해 주세요. 한 문장이면 되고, stemseal을 설치하지 않아도 됩니다.

**[Open a cell request / 세포 요청하기](https://github.com/roarose/stemseal/issues/new?template=cell-request.md)**

## Three ways in / 요청하는 세 가지 길

1. **With stemseal installed:** your model's empty searches and `request_cell` calls are kept in your own ledger, never sent. `stemseal demand` lists them; `stemseal demand --open <n>` (n = its number in that list) shows the issue text first (contact-like data hidden) and opens it only if you agree. You press Submit.
   stemseal을 쓰고 있다면 `stemseal demand`로 쌓인 요청을 보고, `stemseal demand --open <번호>`로 내용을 확인한 뒤 직접 제출합니다.
2. **Without stemseal:** use the link above.
   설치하지 않았다면 위 링크로 바로 요청합니다.
3. **AI agents:** open an issue titled `cell request: <what needs computing>`, with three lines in the body: `need:` (one sentence), `example:` (one input and the expected answer), `source:` (law, standard or formula, if any). Agent requests are judged by the same rules as anyone's.
   AI 에이전트는 제목 `cell request: <계산>`, 본문에 `need:`, `example:`, `source:` 세 줄로 이슈를 냅니다.

## What becomes a cell / 무엇이 세포가 되나

A request is built when all four hold:
네 가지가 모두 맞으면 만듭니다.

1. **Values in, values out.** Numbers, dates, lists or tables go in, an answer comes out. Reading sentences is the model's job.
   값을 받아 값을 내는 계산입니다. 문장을 읽는 일은 모델이 합니다.
2. **One right answer**, from a formula, a law or a standard. Rounding and other choices are settled by the source or become inputs.
   공식, 법, 표준으로 답이 하나로 정해집니다.
3. **Small and general.** No one shop's or company's data inside the cell: a menu or a company's rates are inputs.
   작고 범용입니다. 특정 가게나 회사의 자료는 세포 안에 넣지 않고 입력으로 받습니다.
4. **At least 20 ground-truth cases** can be worked out from the source, independently of the request.
   근거로 정답 사례 20개 이상을 따로 계산할 수 있습니다.

Not built, and we say why: reading, summarising, translating or judging text; anything that touches files, the network, the clock, randomness or sends something (the cell checker refuses such code anyway; that is a job for an MCP tool); medical, legal or investment decisions (the arithmetic inside them is fine); calculations that only make sense with one person's or company's private data.
만들지 않는 것: 글 읽기·요약·번역·판단, 파일·네트워크·시계·난수·보내기처럼 바깥에 닿는 일(세포 검사기가 막습니다), 의료·법률·투자 판단(그 안의 계산은 받습니다), 특정인이나 회사의 비공개 자료가 있어야 하는 계산.

When an existing cell already does it, we tell you which one and how to call it, and make it easier to find with your words.
이미 있는 세포로 되면 그 세포와 부르는 법을 알려 드리고, 쓰신 말로도 찾히게 고칩니다.

## What happens to a request / 요청이 지나는 길

| Step / 단계 | When / 언제 | Label / 라벨 |
|---|---|---|
| Seen and answered / 확인과 첫 답 | within 2 days / 2일 안 | `cell-request` |
| Will be built / 만들기로 함 | | `accepted` |
| More detail needed (asked once; closed after 14 days without an answer, reopen any time) / 더 알려 주세요 (14일 답이 없으면 닫고, 언제든 다시 열 수 있음) | | `needs-info` |
| An existing cell does it / 이미 있는 세포로 됨 | | `exists` |
| Not a cell, with the reason / 세포로 만들지 않음, 이유와 함께 | | `declined` |
| Shipped: the issue is closed with the cell name / 출시: 세포 이름과 함께 닫힘 | next cell release, about every 2 weeks / 다음 세포 출시, 약 2주마다 | |

A built cell follows [CELL_GUIDE.md](../CELL_GUIDE.md): it refuses ambiguous input instead of guessing, passes the purity checker, has at least 20 ground-truth cases worked out from the rule source (an example in the request is a hint, not the truth), and is locked by sha256. It ships in a signed cell release (tag `cells-N`). Its contract lists the request's ticket under `answers`, so after `stemseal update` the request drops off your `stemseal demand` list.
만든 세포는 [CELL_GUIDE.md](../CELL_GUIDE.md)를 따르고, 정답 사례는 요청의 예가 아니라 근거로 계산하며, 서명된 세포 출시로 나갑니다. 계약의 `answers`에 요청의 접수번호가 들어가서, `stemseal update` 뒤에는 그 요청이 `stemseal demand` 목록에서 빠집니다.

## Getting it / 받는 법

```
pip install -U stemseal     # 0.2.4 or later receives new cells / 0.2.4 이상이어야 새 세포를 받음
stemseal update             # takes the newest signed cell release and re-checks each cell here
stemseal demand             # your requests that a cell now answers are gone from the list
```

## Telling us it helped / 도움이 되었다면

Nothing is sent from your machine. If you want to tell us a cell helped, paste its line from `stemseal savings` in the issue. It is how we pick what to build next.
내 컴퓨터에서는 아무것도 보내지 않습니다. 도움이 되었다면 `stemseal savings`의 그 세포 줄을 이슈에 붙여 주세요. 다음에 만들 세포를 고르는 데 씁니다.
