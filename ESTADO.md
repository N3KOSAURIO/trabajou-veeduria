# Veeduría — Pipeline de Voz a Acción

## Estado: 2026-08-06 14:45

### Pipeline (FUNCIONANDO)
```
Usuario → Telegram @Trabajou_bot
  → n8n (GCP: n8n.mork.click/webhook/telegram-veeduria) [wf Z6tA8yImwVoe6URq]
    → HMAC Proxy (GCP:8645, systemd)
      → Hermes Gateway (GCP:8644, webhook trabajou-voice)
        → getFile + Whisper STT + Obsidian + respuesta Telegram
```

### Infraestructura
| Componente | Ubicación | Estado |
|---|---|---|
| Bot Telegram | @Trabajou_bot (Udea1) | ✅ Webhook → n8n.mork.click |
| n8n workflow | GCP Docker, ID Z6tA8yImwVoe6URq | ✅ 4 nodos: Webhook→Parsear→Hermes Proxy+Responder |
| HMAC Proxy | GCP, systemd hermes-hmac-proxy | ✅ Puerto 8645, auto-reinicio |
| Hermes Gateway | GCP, puerto 8644 | ✅ Webhook trabajou-voice |
| Obsidian Vault | GCP Docker ignis | ✅ vault.mork.click, Proyecto veeduria/ |
| iptables | GCP persistente | ✅ Docker→8644+8645 |

### Repositorios
- GitHub: https://github.com/N3KOSAURIO/trabajou-veeduria
- Vault Obsidian: Proyecto veeduria/

### Próximo paso inmediato
- Enviar audio a @Trabajou_bot y verificar respuesta de Hermes
- Si falla: revisar logs del proxy (`journalctl -u hermes-hmac-proxy`) y gateway (`~/.hermes/logs/gateway.log`)

### Notas técnicas
- El HMAC Proxy resuelve la limitación de n8n (no permite require('crypto'))
- Workflow n8n anterior 8kXMXBPv1eROxpUs fue eliminado (estaba corrupto)
- Webhook subscription en GCP: `/home/pixell-bot/.hermes/webhook_subscriptions.json`
