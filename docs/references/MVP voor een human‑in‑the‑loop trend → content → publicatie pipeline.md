# MVP voor een human‑in‑the‑loop trend → content → publicatie pipeline

Een MVP is hier **niet** “een half af product”, maar de **kleinste werkende keten** waarmee je zo snel mogelijk kunt leren of trend‑gedreven, (deels) AI‑gegenereerde content **veilig, compliant en herhaalbaar** gepubliceerd kan worden.  
De juiste MVP is daarom “Wizard‑of‑Oz/Concierge‑achtig”: **automatisering waar het goedkoop en betrouwbaar is**, handmatige review waar platform‑risico en kwaliteitsrisico hoog zijn. citeturn0search0turn0search3turn0search6  
Succes wordt gemeten in **time‑to‑publish, foutkans op policy issues, en kosten per asset**, niet in “views gegarandeerd”. citeturn0search0turn0search6  
Voor trends is een pragmatische MVP‑keuze: SerpApi‑trends + (optioneel) YouTube Data API; de officiële Google Trends API is (per nu) **alpha met beperkte toegang**. citeturn1search2turn9search1  
Publicatie start je met één platform end‑to‑end; uitbreiden kan via adapters zodra OAuth, quota en audits op orde zijn. citeturn4search3turn6search1  

## MVP definitie en acceptatiecriteria

### Heldere definitie van “MVP” in deze context
Gebaseerd op de klassieke MVP‑definitie (“maximale validated learning met minimale effort”) is jouw MVP:

**MVP (man‑in‑the‑middle) = een werkend systeem dat dagelijks:**
1) trend‑signalen ophaalt,  
2) deze omzet in **1–N goedgekeurde content‑drafts** (script + metadata + media‑assets),  
3) **via een review‑stap** door jou wordt geaccordeerd,  
4) en vervolgens **minstens naar één platform** gepubliceerd of publicatie‑klaar gemaakt wordt,  
… met logging/metrics zodat je kunt leren welke inputs en formats leiden tot snelle, veilige publicatie. citeturn0search0turn0search6turn0search3  

De human‑in‑the‑loop variant past bij bekende MVP‑patronen waarbij de “achterkant” deels handmatig is (Wizard‑of‑Oz / Concierge) om risico’s te beperken en sneller te leren. citeturn0search3  

### MVP acceptatiecriteria (Must‑have vs. Stretch)
**Must‑have acceptatiecriteria (MVP “done”)**
- **End‑to‑end keten werkt**: ingest → scoring → draft → review → publish/export (minstens 1 platform).  
- **Idempotente jobs**: dezelfde input veroorzaakt geen dubbele posts of dubbele kosten na retry.  
- **Audit trail**: elke output is te herleiden naar input‑trends, promptversies, modelversie, en assets.  
- **Policy & compliance gates aanwezig**:
  - “AI/altered” disclosure‑flagging voor YouTube‑achtige flows waar relevant. citeturn3search2turn3search6  
  - AI‑labeling workflow voor TikTok‑achtige content waar realistische AIGC gebruikt is. citeturn3search1  
  - Copyright‑check: alleen eigen/gelicentieerde assets of aantoonbaar toegestane bronnen. citeturn3search3  
- **Security baseline**:
  - Secrets niet in code, tokens encrypted at rest, least‑privilege scopes. (OAuth‑richtlijnen en “geen client secret in client code” waar van toepassing). citeturn6search1turn6search21  
- **Operability**: monitoring op job‑falen, API‑quota en publish‑success rate. (YouTube quota baseline & audit‑pad bekend). citeturn0search1turn4search3  

**Stretch criteria (na MVP)**
- Multi‑platform publish (2–5 platforms) met dezelfde content‑bron.  
- Automatische scheduling per platform + A/B metadata varianten.  
- Semi‑automatische “compliance advisor” (LLM) die jouw reviewtijd halveert zonder extra policy‑risico.

## MVP pipeline en implementatieplan

### Aanbevolen MVP‑scope (praktisch en audit‑vriendelijk)
**Kernkeuze:** bouw eerst één robuuste pipeline met export/publish naar één platform (meestal het meest “API‑volwassen” dat je toch al gebruikt). Voor YouTube heb je duidelijke OAuth‑flows en upload‑guides; quota is standaard 10.000 units/dag en een upload kost ~100 units. citeturn0search1turn0search4turn6search1turn6search19  
**Trends‑bron:** SerpApi “Trending Now” + (optioneel) SerpApi “Google Trends API” voor interest‑over‑time/related queries. citeturn9search1turn8search0turn8search1  
**Waarom niet primair de officiële Google Trends API?** Die is alpha met beperkte toegang; voor MVP wil je een dependency met voorspelbare beschikbaarheid. citeturn1search2turn1search5  

### Mermaid flowchart (MVP human‑in‑the‑loop)

```mermaid
flowchart TD
  A[Scheduler: dagelijks/2x per dag] --> B[Ingest: SerpApi Trending Now + optional YouTube signals]
  B --> C[(Postgres: topics, signals, scores, drafts)]
  C --> D[Scoring + Dedup + Risk heuristics]
  D --> E[LLM Draft: script + titel + tags + captions + disclaimers]
  E --> F[Compliance Gate: copyright + AIGC/altered checks + ad disclosure]
  F --> G[Media Assembly: TTS + template render + thumbnails]
  G --> H[Review UI: edit/approve/reject]
  H --> I[Publish Adapter: YouTube upload (unlisted) OR export bundle]
  I --> J[Monitoring: logs + quota + metrics dashboards]
  J --> D
```

### Stap‑voor‑stap implementatieplan (met componenten en API‑flows)

**Stap 1 — Project skeleton & storage**
- Zet een repo op met:
  - `api/` (FastAPI), `workers/` (queue), `core/` (config/secrets), `db/` (migraties), `pipelines/` modules.
- Database: Postgres (metadata, status, versies) + object storage (audio, mp4, thumbnails, captions).
- Definieer een “content unit” als primaire entity: `ContentItem` met states: `INGESTED → SCORED → DRAFTED → ASSEMBLED → REVIEWED → PUBLISHED/EXPORTED`.

**Stap 2 — Ingest (SerpApi)**
- Implementatie:
  - Call `engine=google_trends_trending_now`, met `geo`, `hours` (4/24/48/168), optioneel `category_id`. citeturn9search1  
  - Sla per trend op: query/title, traffic/velocity signal, gerelateerde artikelen (indien aanwezig), timestamp, geo, categorie.
- Optioneel: verrijking via SerpApi Google Trends “Interest over time” (`engine=google_trends`, `data_type=TIMESERIES`) en related queries (`data_type=RELATED_QUERIES`). citeturn8search0turn8search1  

**Stap 3 — Scoring (selectie van onderwerpen)**
- Doel: reduceer 100+ trends naar bijv. top 5 voorstellen/dag.
- Score‑features (MVP):
  - **Freshness**: “hours” window + timestamp.
  - **Geo fit**: NL/EU/wereld (afhankelijk van je kanaal).
  - **Intent proxy**: presence of “related queries” en breakout‑signalen. citeturn8search1  
  - **Content feasibility**: kun je binnen 30–60 min een veilige explainable video maken?
  - **Risk rating**: nieuws/gezondheid/politiek → hogere drempel; content die realistische AIGC zou vereisen → hogere drempel. citeturn3search2turn3search1  
- Dedup:
  - Normaliseer topic strings; cluster met embeddings; blokkeer duplicaten in 7–14 dagen.

**Stap 4 — LLM generation (draft pack)**
- Output per geselecteerd topic:
  - Hook (0–3 sec), outline, full script (short/long), caption‑regels, titelvarianten, tags/hashtags, CTA.
- Voeg “compliance hints” toe:
  - Moet dit AI/altered gelabeld worden? (YouTube) citeturn3search2turn3search6  
  - Is dit realistische AI‑generated content (TikTok labeling)? citeturn3search1  
  - Is er affiliate/sponsor context? Dan disclosure‑tekst genereren. citeturn4search0turn4search2  

**Stap 5 — Compliance checks (hard gate vóór media)**
- **Copyright gate:** assets moeten licentie‑proof zijn; Rijksoverheid: auteursrechtelijk materiaal alleen gebruiken met toestemming; thuiskopie mag niet openbaar gemaakt worden. citeturn3search3  
- **Ad disclosure gate (NL):** reclameregels voor influencer marketing: reclame moet herkenbaar zijn en relevante relatie moet duidelijk gemaakt worden. citeturn4search0turn4search2  
- **AIGC/altered gate:**  
  - YouTube: “altered content” disclosure voor betekenisvol gewijzigde of synthetische realistische content. citeturn3search2turn3search6  
  - TikTok: label realistische AIGC; onjuist labelen kan ook een overtreding zijn. citeturn3search1  

**Stap 6 — Media assembly (template‑based)**
- MVP‑aanpak: **template video** (B‑roll/stock of abstract visuals) + TTS + captions + thumbnail.
- Voor TTS en image assets: prijspunten verschillen per provider; voor kostenbewaking leg je per asset cost attribution vast (tokens, chars, renders). citeturn1search4turn1search1  

**Stap 7 — Review UI (man‑in‑the‑middle)**
- UI toont:
  - Trendbron + score‑uitleg, script, captions, thumbnail, risico‑flags.
- Acties:
  - edit script/metadata, markeer “altered/synthetic” waar nodig, approve/reject/hold.
- Dit is het punt waar je “human judgement” inzet: de MVP‑logica is leren met minimale risico’s. citeturn0search0turn0search6  

**Stap 8 — Publicatieadapter (start met 1 platform)**
- **YouTube (aanbevolen eerste adapter):**
  - OAuth 2.0 (geen service account flow voor normale accounts). citeturn6search1  
  - Upload guide + Python sample beschikbaar; upload is write‑cost ~100 quota units. citeturn6search19turn0search4  
  - Quota default 10.000/dag; quota‑uitbreiding vereist compliance audit form. citeturn0search1turn4search3  
  - MVP‑publicatie: upload als **unlisted** + handmatige switch naar public kan in reviewfase, zodat je geen “public mistakes” maakt.
- **TikTok (MVP als export/draft‑pad):**
  - Official product: Direct Post (direct publiceren) of Upload API (draft). citeturn3search19turn5search0  
  - Audit/vetting is onderdeel van toegang/opschaling; officiële communicatie noemt partners die via audit toegang krijgen. citeturn3search15turn5search13  
  - In de praktijk bestaan “unaudited” beperkingen (private‑only) bij Direct Post in integratie‑ecosystemen; behandel dit als veranderlijk detail, niet als contract. citeturn5search3  
- **Instagram (MVP: later of parallel als export):**
  - Publicatie‑limiet: 100 API‑published posts per 24h (rolling). citeturn0search2turn6search2  
  - Tokens zijn OAuth 2.0 access tokens; voor veel calls vereist. citeturn7search2turn6search5  
  - Graph API rate limiting toepassen met retries/backoff. citeturn2search0  
- **X (MVP: later):**
  - Endpoint‑rate limits bestaan; overschrijding geeft 429. citeturn1search0  
  - OAuth 2.0 user context (Authorization Code + PKCE) is het aanbevolen pad voor user‑context endpoints. citeturn7search1turn7search4  

## Agent- en moduleontwerp met FSD’s

### Uitbreidbaar agent‑ontwerp (ontwikkelpad)
Het “agentic” aspect moet in MVP vooral betekenen: **taken opdelen in modules met strikte interfaces**, zodat je later modules kunt vervangen (andere trendbron, andere LLM, extra publish adapters) zonder de rest te herschrijven.

**Ontwikkelpad**
1) **Deterministische pipeline** (MVP): expliciete stappen + queue + review.  
2) **Assisted agent**: LLM genereert voorstellen + risicoanalyse, maar publish blijft gated.  
3) **Semi‑autonoom**: auto‑publish alleen voor low‑risk niches + shadow mode monitoring.  
4) **Multi‑account opschaling**: per account policy configs, quota budgets, rollbacks.

### FSD‑overzicht (modules, inputs/outputs, kernrisico)
| Module | Primair doel | Inputs | Outputs | Kritieke risico’s |
|---|---|---|---|---|
| Ingest | Trenddata verzamelen | SerpApi trends, (optioneel) extra signals | `TopicSignal[]` | API‑fouten, duplicaten, geo‑mismatch citeturn9search1turn9search4 |
| Scoring | Selectie + prioriteit | `TopicSignal[]` | `RankedTopic[]` | Bias naar clickbait; onvoldoende novelty |
| LLM‑generation | Draft pack genereren | `RankedTopic` + templates | `DraftPack` | Hallucinaties; policy‑risico; te generiek |
| Media‑assembly | Video/audio/image maken | `DraftPack` + assets | `RenderBundle` | Copyright; render‑fail; hoge kosten citeturn3search3turn1search4 |
| Review UI | Human approval | `RenderBundle` + flags | `ApprovedContent` | Human fouten; te lange review time |
| Publish adapters | Publiceren per platform | `ApprovedContent` + tokens | `PublishResult` | OAuth issues; rate limits; audits/quota citeturn4search3turn2search0turn1search0 |
| Monitoring | Observability + KPI’s | logs/metrics/events | alerts/dashboards | Blinde vlekken; budget runaway |

### FSD‑template (YAML)
```yaml
module: <name>
owner: <you/team>
goal: <what success means>
scope:
  in: [<capabilities in scope>]
  out: [<explicit exclusions>]

interfaces:
  inputs:
    - name: <input_name>
      schema: <pydantic_model_or_jsonschema_ref>
  outputs:
    - name: <output_name>
      schema: <pydantic_model_or_jsonschema_ref>

dependencies:
  internal: [<db, queue, storage>]
  external_apis:
    - provider: <api>
      auth: <oauth/api_key>
      rate_limits: <known limits or "unknown">
      docs_ref: <doc link id in repo>

idempotency:
  key: <deterministic key e.g. topic_hash+date>
  behavior_on_retry: <safe/unsafe details>

security:
  secrets: <where stored>
  data_classification: <public/internal/personal>
  logging_redaction: <rules>
  token_storage: <encrypted_at_rest yes/no>

compliance_checks:
  - name: copyright
    rule: <pass/fail criteria>
  - name: ads_disclosure
    rule: <pass/fail criteria>
  - name: aigc_labeling
    rule: <pass/fail criteria>

error_handling:
  retries: <policy>
  fallbacks: <manual export, skip, etc.>
  alerting: <who/when>

metrics:
  - name: <metric>
    type: <counter/gauge/histogram>
    target: <threshold>

tests:
  unit: <what to test>
  integration: <what to mock>
  e2e: <staging accounts>
```

### Voorbeeld FSD’s per module (compact, MVP‑niveau)

**Ingest (SerpApi)**
```yaml
module: ingest.serpapi_trending_now
goal: "Dagelijks trending topics ophalen (NL + optioneel US) en opslaan"
interfaces:
  inputs:
    - name: ingest_run
      schema: {geo: str, hours: int, category_id: int|null}
  outputs:
    - name: topic_signals
      schema: TopicSignal[]
dependencies:
  external_apis:
    - provider: serpapi_google_trends_trending_now
      auth: api_key
      rate_limits: "plan-based"
idempotency:
  key: "sha256(geo+hours+category_id+date_bucket)"
security:
  secrets: "server env / secret manager"
compliance_checks: []
metrics:
  - {name: ingest_topics_count, type: gauge, target: ">= 20/dag"}
  - {name: ingest_latency_ms, type: histogram, target: "< 3000ms p95"}
```

**Scoring**
```yaml
module: scoring.rank_topics
goal: "Top N onderwerpen kiezen met risico-flagging"
interfaces:
  inputs: [{name: topic_signals, schema: TopicSignal[]}]
  outputs: [{name: ranked_topics, schema: RankedTopic[]}]
idempotency:
  key: "topic_hash+run_id"
compliance_checks:
  - name: aigc_risk
    rule: "flag if requires realistic synthetic depiction"
metrics:
  - {name: scoring_selected_count, type: gauge, target: "5-10/dag"}
```

**LLM‑generation**
```yaml
module: llm.generate_draft_pack
goal: "Script + metadata + captions + disclosures genereren"
interfaces:
  inputs: [{name: ranked_topic, schema: RankedTopic}]
  outputs: [{name: draft_pack, schema: DraftPack}]
compliance_checks:
  - name: ads_disclosure
    rule: "if affiliate/sponsor template -> include disclosure text"
  - name: hallucination_guard
    rule: "require sources list or mark as commentary"
metrics:
  - {name: llm_cost_eur_per_draft, type: gauge, target: "< €0.20"}
```

**Media‑assembly**
```yaml
module: media.assemble_template_video
goal: "TTS + captions + template render -> mp4 bundle"
interfaces:
  inputs: [{name: draft_pack, schema: DraftPack}]
  outputs: [{name: render_bundle, schema: RenderBundle}]
compliance_checks:
  - name: copyright
    rule: "all assets must be tagged licensed=true"
metrics:
  - {name: render_time_sec, type: histogram, target: "< 180s p95"}
```

**Review UI**
```yaml
module: ui.review_and_approve
goal: "Mens keurt content goed of wijzigt"
interfaces:
  inputs: [{name: render_bundle, schema: RenderBundle}]
  outputs: [{name: approval_decision, schema: ApprovalDecision}]
metrics:
  - {name: review_time_sec, type: histogram, target: "< 300s p50"}
```

**Publish adapter (YouTube eerste)**
```yaml
module: publish.youtube_upload
goal: "Upload naar YouTube als unlisted + metadata"
interfaces:
  inputs: [{name: approved_content, schema: ApprovedContent}]
  outputs: [{name: publish_result, schema: PublishResult}]
dependencies:
  external_apis:
    - provider: youtube_data_api
      auth: oauth2
      rate_limits: "quota units per day"
compliance_checks:
  - name: altered_content_disclosure
    rule: "if realistic synthetic/altered -> require disclosure flag in metadata + UI confirmation"
metrics:
  - {name: publish_success_rate, type: gauge, target: ">= 95%"}
```

**Monitoring**
```yaml
module: ops.monitoring
goal: "Alerts + dashboards + quota tracking"
interfaces:
  inputs: [{name: events, schema: PipelineEvent[]}]
  outputs: [{name: alerts, schema: Alert[]}]
metrics:
  - {name: pipeline_failure_rate, type: gauge, target: "<= 2%"}
  - {name: youtube_quota_used, type: gauge, target: "<= 80%/dag"}
```

## Technische stack: libraries, code‑map en voorbeeldsnippets

### Benodigde libraries (MVP)
Python (typisch):
- API/HTTP: `httpx` of `requests`, `tenacity` (retries), `pydantic` (schemas)
- Backend: `fastapi`, `uvicorn`
- Worker/queue: `celery` + `redis` (of `rq`)
- DB: `sqlalchemy` + `psycopg` (Postgres)
- Migraties: `alembic`
- Media: `ffmpeg` (CLI), optioneel `moviepy`, subtitles: `pysrt`
- Observability: `structlog`, `sentry-sdk`, `prometheus-client`
- Tests: `pytest`, `pytest-asyncio`, `vcrpy` (API recordings)

### Voorbeeld Python‑architectuur (code map)
```text
app/
  core/
    config.py
    logging.py
    secrets.py
  db/
    models.py
    session.py
    migrations/
  ingest/
    serpapi_trending_now.py
    serpapi_trends.py
  scoring/
    features.py
    ranker.py
    dedupe.py
  llm/
    prompts/
      shortform.md
      longform.md
      compliance.md
    client.py
    generate.py
  media/
    tts.py
    assets.py
    render_ffmpeg.py
    captions.py
  review/
    api.py
    ui_streamlit.py
  publish/
    youtube.py
    export_bundle.py
  ops/
    metrics.py
    alerts.py
  jobs/
    celery_app.py
    tasks.py
    scheduler.py
tests/
  unit/
  integration/
  e2e/
```

### Snippet: SerpApi ingest (Trending Now)
```python
import os, httpx
from tenacity import retry, stop_after_attempt, wait_exponential

SERPAPI_KEY = os.environ["SERPAPI_KEY"]

@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=8))
def fetch_trending_now(geo="NL", hours=24, category_id=None):
    params = {
        "engine": "google_trends_trending_now",
        "geo": geo,
        "hours": hours,
        "api_key": SERPAPI_KEY,
    }
    if category_id is not None:
        params["category_id"] = category_id
    r = httpx.get("https://serpapi.com/search", params=params, timeout=30)
    r.raise_for_status()
    return r.json()
```

### Snippet: YouTube OAuth — waarom server‑side
YouTube Data API gebruikt OAuth 2.0; de service‑account flow is voor normale uploads niet geschikt en wordt expliciet benoemd als niet ondersteund in de algemene OAuth‑guide. citeturn6search1turn6search4  
Daarom: bewaar refresh tokens server‑side, encrypted, en gebruik de officiële client libraries waar mogelijk. citeturn6search4turn6search21  

```python
# Pseudocode (schets): tokens server-side bewaren en refreshen.
# Gebruik in praktijk google-auth + google-api-python-client.

def store_refresh_token(user_id: str, refresh_token: str):
    encrypted = encrypt(refresh_token)  # KMS/fernet
    db.save(user_id=user_id, refresh_token=encrypted)

def get_access_token(user_id: str) -> str:
    refresh_token = decrypt(db.load(user_id).refresh_token)
    return refresh_access_token(refresh_token)
```

## UI-keuzes en trade-offs

### Keuze 1: FastAPI + simpele server‑rendered admin (aanbevolen voor MVP)
**Plus**
- Eén backend voor API + auth + storage + UI endpoints.
- Makkelijk te combineren met Celery/Redis en RBAC.

**Min**
- UI bouw kost iets meer tijd dan Streamlit als je snel wilt itereren.

### Keuze 2: Streamlit review‑dashboard (snelste “human gate”)
**Plus**
- Snel prototypes: topic‑lijst → preview → approve.
- Ideaal voor jou als “operator”.

**Min**
- Minder geschikt voor multi‑user, RBAC, uitgebreide audit logging.

### Keuze 3: React frontend + FastAPI backend (beste UX, duurder in MVP)
**Plus**
- Beste editor experience (script editor, preview, diff, approvals).
- Schaalbaar naar multi‑operator.

**Min**
- Extra werk (frontend build + auth flows + deployment).

**Praktische MVP‑aanbeveling:** start met Streamlit of minimale FastAPI admin; migratie naar React pas wanneer review‑bottleneck >30–60 min/dag wordt.

## Acceptatiecriteria, testplan en KPI’s

### KPI‑set (MVP‑focus)
1) **Time‑to‑publish**  
   - Definitie: tijd vanaf ingest‑run start tot publish/export completed, per content item.  
   - Target (MVP): p50 < 60 min; p90 < 180 min.

2) **False‑positive policy flags (intern)**  
   - Definitie: % items dat je tool “hoog risico” markeert, maar na review toch veilig blijkt.  
   - Target: < 30% (je wilt niet verzuipen in over‑conservatieve flags).

3) **Policy incidents (extern)**  
   - Definitie: % gepubliceerde items met platform‑removal/age restriction/label‑issues.  
   - Target: < 2% in MVP, omdat je bewust human‑in‑the‑loop inzet.

4) **Cost per asset**  
   - Definitie: (LLM + TTS + beeld + render compute + trend API) / gepubliceerd item.  
   - Target (MVP): stabiel en voorspelbaar; stel een hard budget per item (bijv. €0,50–€2,00 zonder generatieve video).

5) **Throughput**  
   - Definitie: # items/dag dat betrouwbaar door de keten gaat.  
   - Target (MVP): 1–3/dag consistent > 14 dagen.

### Testplan (laag → hoog)
**Unit tests**
- Normalisatie/dedup (topic hashing), scoringfunctie, schema‑validatie.

**Integration tests**
- SerpApi ingest: contract test op key fields.
- LLM: mock responses + schema enforcement (geen vrije tekst waar JSON verwacht wordt).

**E2E tests (staging accounts)**
- Eén volledige run met:
  - (a) unlisted upload naar YouTube,  
  - (b) export bundle voor TikTok/Instagram (handmatige publish).  
- Quota‑budget check: uploads en search calls binnen daily quota; default quota 10.000 units/dag, upload ~100. citeturn0search1turn0search4  

**Chaos / failure tests**
- Forceer: API 429, timeouts, token expiry → pipeline moet retryen en veilige fallback doen.

## Milestones, tijd en kosten

### Milestone‑tabel (MVP → uitbreidbaar)
| Milestone | Scope | Output | Tijd (indicatief) | Directe kosten/maand (indicatief) |
|---|---|---|---:|---:|
| M0 Foundations | repo, DB, queue, schemas, logging | werkende skeleton + 1 job | 2–4 dagen | €10–€50 infra |
| M1 Ingest + opslag | SerpApi Trending Now + opslag + dedup | topic feed + history | 3–5 dagen | SerpApi free mogelijk; pricing plan‑based citeturn6search0turn9search1 |
| M2 Scoring + shortlist | scoring + risk flags + top‑N | daily shortlist | 3–5 dagen | n.v.t. |
| M3 LLM draft pack | scripts + metadata + captions + disclosure text | DraftPack per topic | 4–7 dagen | LLM‑kosten volgens pricing; stel budgets in citeturn1search1turn1search4 |
| M4 Media assembly | TTS + template render + thumbnails | mp4 bundle | 5–10 dagen | TTS en render compute; prijzen per provider citeturn1search4turn1search1 |
| M5 Review UI | approve/edit/reject + audit log | operator workflow | 4–8 dagen | n.v.t. |
| M6 Publish v1 | YouTube upload (unlisted) + monitoring | end‑to‑end publicatie | 5–10 dagen | geen directe API fee, wel quota/audit traject citeturn4search3turn6search1 |

**Belangrijke “niet‑maakbare” planning factor:** quota‑uitbreiding bij YouTube vereist een compliance audit en formulieren; dit kan je doorlooptijd beïnvloeden. citeturn4search3turn4search11  

## MVP-risico’s, mitigaties en platform checklist

### MVP‑specifieke risico’s + mitigaties (kort en praktisch)
| Risico | Waarom in MVP relevant | Mitigatie in MVP |
|---|---|---|
| Onbetrouwbare trendbron (official Trends API alpha) | Toegang beperkt → pipeline kan stilvallen | Gebruik SerpApi als primaire bron; official Trends API pas later als optional adapter citeturn1search2turn9search1 |
| OAuth/token beheer fout | Publish adapters vallen om, of security incident | Server‑side OAuth, encrypt refresh tokens, rotate secrets; volg platform OAuth guides citeturn6search1turn7search2turn7search1 |
| Quota/audit blokkades bij YouTube | Default quota, extra quota vereist audit | Minimaliseer write/search calls; monitor quota; audit‑pad klaarzetten citeturn0search1turn4search3 |
| Copyright schending door assets | Snelle removals/claims | Asset registry + licentie metadata; “no‑license = no‑publish” gate citeturn3search3 |
| Onvoldoende disclosure van AIGC/altered | Labels verplicht, risico op enforcement | Review UI verplicht keuze: disclosure ja/nee + rationale; templates voor beide citeturn3search2turn3search1 |
| Reclame/affiliate niet herkenbaar | NL regels: herkenbaarheid | Auto‑disclosure text + checklist in review UI citeturn4search0turn4search2 |
| Over‑automatisering (spam‑achtig) | Ban/quality issues | MVP throughput laag (1–3/dag), sterke human gate, variatie‑regels |

### Checklist: audits, OAuth en publicatie‑vereisten (MVP klaarzetten)

**YouTube**
- OAuth 2.0 implementeren (web server of installed app flow). citeturn6search1turn6search4turn6search13  
- Upload guide testen met staging kanaal. citeturn6search19  
- Quota‑budget bewaken (default 10.000 units/dag; upload ~100). citeturn0search1turn0search4  
- Plan voor compliance audit / quota extension form zodra nodig. citeturn4search3turn4search11  
- Disclosure workflow voor altered/synthetic content (indien relevant). citeturn3search2turn3search6  

**TikTok**
- Login Kit/OAuth 2.0 conceptueel opnemen (user authorization). citeturn7search0turn7search3  
- Kies flow: Direct Post vs Upload (draft). citeturn3search19turn5search0  
- Houd rekening met partner/audit traject voor brede publicatie; start met export/draft strategie. citeturn3search15turn5search13  
- AI‑labeling check: realistische AIGC labelen. citeturn3search1  

**Instagram (Meta)**
- OAuth 2.0 access tokens + permissions (app‑scoped). citeturn7search2turn6search5  
- Content publishing limiet (100 posts/24h rolling) monitoren. citeturn0search2turn6search2  
- Graph API rate limiting + backoff. citeturn2search0  

**X**
- Rate limits per endpoint respecteren; 429 handling. citeturn1search0  
- OAuth 2.0 Authorization Code + PKCE voor user‑context endpoints (posten). citeturn7search1turn7search4  

**Nederland (reclame/copyright)**
- Reclameregels influencer marketing: disclosure (#ad e.d.) wanneer relevante relatie bestaat. citeturn4search0turn4search2  
- Auteursrecht: gebruik van boeken/films/foto’s/muziek alleen met toestemming; thuiskopie niet openbaar maken. citeturn3search3