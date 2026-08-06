# Veeduría — Pipeline de Voz a Acción vía Telegram

Bot: [@Trabajou_bot](https://t.me/Trabajou_bot)

## Arquitectura

```
Usuario → Telegram (@Trabajou_bot)
  → webhook → n8n (GCP: n8n.mork.click)
    → parsea mensaje + descarga audio (getFile)
    → HMAC-SHA256 → Hermes webhook (GCP: puerto 8644)
      → transcribe (Whisper STT)
      → planifica en Obsidian (vault.mork.click)
      → ejecuta acciones
      → responde a Telegram (sendMessage)
```

## Infraestructura

| Componente | Ubicación | Detalle |
|---|---|---|
| Telegram Bot | @Trabajou_bot | Webhook → n8n.mork.click/webhook/telegram-veeduria |
| n8n | GCP (Docker) | Workflow `8kXMXBPv1eROxpUs` — "Veeduria — Recepcion Telegram" |
| Hermes Gateway | GCP (host) | Puerto 8644, webhook `/webhooks/trabajou-voice` |
| Obsidian Vault | GCP (Docker ignis) | vault.mork.click, carpeta `Proyecto veeduria/` |

## Workflow n8n (7 nodos)

1. **Recibir Telegram** — Webhook POST `telegram-veeduria`
2. **Parsear mensaje** — Extrae chat_id, user, file_id, duración
3. **¿Tiene audio?** — IF condicional
4. **Obtener File Path** — `getFile` de Telegram API
5. **Preparar envío a Hermes** — Construye payload + HMAC-SHA256
6. **Enviar a Hermes** — POST a `http://172.17.0.1:8644/webhooks/trabajou-voice`
7. **Responder Telegram** — "🎙️ Audio recibido. Procesando con IA..."

## Hermes Webhook

- **URL:** `http://172.17.0.1:8644/webhooks/trabajou-voice`
- **Secret:** `vRXPvWnLb6ORXzG4JkTMhVcyD98Vt0kfvLaRNa9kwqs`
- **Deliver:** Telegram (sendMessage al chat_id del payload)
- **Skills:** obsidian, knowledge-os-workflow
- **Flujo:** descarga audio → transcribe (Whisper STT) → analiza → planifica Obsidian → ejecuta → responde

## Payload (n8n → Hermes)

```json
{
  "voice_file_url": "https://api.telegram.org/file/bot<TOKEN>/...",
  "chat_id": 123456789,
  "from_user": "nye",
  "instruction_text": "texto adjunto",
  "voice_duration": 15
}
```

## Seguridad

- HMAC-SHA256 en cada request n8n → Hermes
- Regla iptables persistente: solo red Docker (172.17.0.0/16) accede a puerto 8644
- Token de bot Telegram en secrets/
- n8n API key en secrets/

## Archivos del proyecto

```
Proyectos/Trabajou/
├── README.md              # Este archivo
├── scripts/
│   ├── create_n8n_workflow.py   # Creación inicial del workflow
│   ├── inspect_n8n.py           # Inspección de workflows
│   └── fix_n8n_workflow.py      # Corrección de FK constraints
```

## Pendiente

- [x] Webhook Telegram → n8n configurado
- [x] Workflow n8n con descarga de audio
- [x] Hermes webhook en GCP con deliver=telegram
- [x] Conectividad Docker → Hermes (iptables)
- [ ] Probar con un audio real
- [ ] Refinar prompt de Hermes según resultados
- [ ] Drive OAuth (para backup de transcripciones)
