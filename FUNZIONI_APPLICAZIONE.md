# Field Manager — Descrizione Funzionale

## Panoramica

Field Manager è una piattaforma web Django per la gestione di interventi tecnici sul campo (field service management). Permette di tracciare casi, pianificare interventi, raccogliere media dai tecnici e analizzarli automaticamente tramite AI.

---

## Ruoli Utente

| Ruolo | Accesso |
|---|---|
| **Admin** | Accesso completo: utenti, clienti, casi, interventi, KPI, processi AI |
| **Case Manager** | Gestione clienti, casi, interventi, KPI |
| **Field Technician** | Visualizzazione dei propri interventi, upload media |
| **Customer Contact** | Visibilità limitata ai propri casi |

---

## Modulo Autenticazione

- Login/Logout tramite email e password
- Profilo utente (dati anagrafici, ruolo, telefono)
- Gestione utenti (solo Admin): creazione, attivazione/disattivazione, reset password
- Associazione opzionale utente–cliente (per i contatti cliente)

---

## Gestione Clienti

- Anagrafica clienti con codice univoco, indirizzo, email e telefono di contatto
- Attivazione/disattivazione cliente
- Elenco casi per cliente

---

## Gestione Casi

Ogni **caso** rappresenta una richiesta di intervento tecnico.

**Attributi principali:**
- Numero caso auto-generato (formato `CASE-YYYY-NNNNN`)
- Cliente e contatto cliente
- Case Manager assegnato
- Tipo di intervento, priorità (low / medium / high / critical)
- Indirizzo del sito (con coordinate GPS opzionali)
- Titolo, descrizione, data incidente
- Durata stimata, SLA deadline
- Sorgente: manuale, email AI, portale cliente, API

**Ciclo di vita del caso:**
`Opening → Assessment → Intervention → Closing → Closed`

**Funzioni disponibili:**
- Creazione e modifica caso
- Avanzamento di stato
- Allegati al caso (upload su S3)

---

## Gestione Interventi

Ogni caso può avere uno o più **interventi sul campo** (`SiteIntervention`), assegnati a un tecnico.

**Attributi principali:**
- Tecnico e Case Manager assegnati
- Stato: Assigned / In Progress / Completed / Cancelled
- Data/ora di assegnazione e pianificazione
- Check-in e check-out con timestamp e coordinate GPS
- Note del tecnico, esito (Resolved / Partial / Escalated / No Access)
- Costo stimato

**Funzioni disponibili:**
- Creazione e assegnazione intervento a partire da un caso
- Modifica stato e note
- Visualizzazione durata effettiva (checkout − checkin)
- AI Summary: report automatico generato da Claude al termine dell'elaborazione di tutti i media

---

## Gestione Media

I tecnici possono caricare file multimediali direttamente da un intervento.

**Tipi supportati:** Immagine, Audio, Video, Documento

**Funzioni disponibili:**
- Upload su Amazon S3 (`lab-ibpa-demo2-bucket`)
- Galleria media per intervento con anteprima e metadati
- Download tramite URL pre-firmato S3 (scadenza 1 ora)
- Eliminazione file
- Visualizzazione dati AI per singolo file

---

## Pipeline AI Agentica (WXO)

Dopo ogni upload, viene avviata in background (Celery) una pipeline che elabora il file tramite **IBM Watson Orchestrate (WXO)** in due passi:

### Step 1 — Estrazione (agente specializzato per tipo)

| Categoria file | Agente WXO |
|---|---|
| Immagine | `image_description_agent` |
| Audio / Video | `video_audio_agent` |
| Documento / Foglio / Archivio | `doc_spreadsheet_data_unknown_agent` |

L'agente riceve: chiave S3, bucket, categoria MIME, estensione.
Restituisce un JSON strutturato con trascrizione, descrizione o contenuto estratto.

### Step 2 — Output Agent

L'agente `output_agent` riceve il risultato dell'estrazione e lo assembla nel formato finale, producendo un JSON completo salvato in `InterventionMedia.ai_full_data`.

### Risultati salvati sul record media

| Campo | Contenuto |
|---|---|
| `ai_description` | Descrizione testuale del file |
| `ai_transcription` | Trascrizione (audio/video/doc) |
| `ai_classification` | Categoria MIME (image/audio/video/document) |
| `ai_full_data` | JSON completo restituito dall'output agent |
| `ai_processed_at` | Timestamp elaborazione |
| `sync_status` | `processed` al completamento |

### Tracciamento processi (`MediaProcess`)

Ogni esecuzione della pipeline viene registrata nella tabella `fm_media_processes` con stato (`pending → running → completed / failed`), task Celery ID, tempi di inizio/fine, risultato e messaggio di errore.

---

## Pipeline AI Alternativa (Claude diretto)

Esiste un secondo task Celery (`process_media_ai`) che usa direttamente l'API **Anthropic Claude** (senza WXO):
- Analizza il file in base al tipo (trascrizione audio, descrizione immagine, ecc.)
- Al termine di tutti i media di un intervento, genera automaticamente un **AI Summary** sull'intervento tramite Claude, con findings, issues, raccomandazioni e valutazione esito.

---

## Assistente Agentico Embedded (WXO Launcher)

Su alcune pagine dell'applicazione è presente un **launcher Watson Orchestrate** embeddato che permette agli utenti di interagire con un agente conversazionale contestuale alla pagina.

**Configurazione:** tramite variabili d'ambiente
- `WXO_EMBED_ENABLED` — abilita il launcher
- `WXO_EMBED_HOST_URL` — URL della Developer Edition WXO (es. `http://localhost:3000`)
- `WXO_EMBED_ORCHESTRATION_ID` — ID dell'orchestrazione
- `WXO_PAGE_AGENTS` — mappa URL-name → agent ID (configura quale agente appare su quale pagina)

**Pagine attualmente configurate con agente:**
- Lista casi, Dettaglio caso, Crea caso, Modifica caso

---

## KPI Dashboard

Pannello riservato ad Admin e Case Manager con indicatori operativi:
- Numero casi per stato e priorità
- Numero interventi per stato
- Media dei tempi di completamento
- Volume media caricati e stato elaborazione AI

---

## Monitor Processi AI

Pagina riservata agli Admin (`/processes/`) che mostra l'elenco di tutti i `MediaProcess` con stato, file associato, tempi e risultato/errore.

---

## Notifiche

Sistema di notifiche interne per gli utenti (tabella `notifications`), con flag di lettura.

---

## Audit Log

Ogni azione rilevante (creazione, modifica, cambio stato) viene registrata in `audit_log` con:
- Utente, azione, modello, ID oggetto, IP, delta (modifiche JSON), timestamp.

---

## Infrastruttura

| Componente | Tecnologia |
|---|---|
| Web framework | Django 4.2 |
| Database default (sistema Django) | PostgreSQL su AWS RDS — schema `django` |
| Database app (dati applicativi) | PostgreSQL su AWS RDS — schema `public` |
| Storage media | Amazon S3 (`eu-west-1`) |
| Task queue | Celery + broker configurabile |
| AI agentica | IBM Watson Orchestrate (Developer Edition) |
| AI diretta | Anthropic Claude (claude-3-5-sonnet) |
