#!/usr/bin/env python3
"""
Fix the Trabajou n8n workflow v3 — match Axion pattern exactly.
"""
import sqlite3, json, uuid, datetime as dt

BOT_TOKEN = "8631426003:AAHrmEzSWDNBcDkwWnA3c__qgkpg4UzegT8"
WF_ID = "trabajou-voice"
WF_NAME = "Trabajou — Voz a Instrucciones"

# === Nodes ===
nodes = [
    {
        "parameters": {"rule": {"interval": [{"field": "seconds", "secondsInterval": 30}]}},
        "id": uuid.uuid4().hex[:16], "name": "Cada 30s",
        "type": "n8n-nodes-base.scheduleTrigger", "typeVersion": 1.2, "position": [0, 0]
    },
    {
        "parameters": {
            "method": "POST",
            "url": "https://api.telegram.org/bot{}/getUpdates".format(BOT_TOKEN),
            "sendBody": True,
            "bodyParameters": {"parameters": [
                {"name": "offset", "value": "={{ $getWorkflowStaticData('global').offset || 0 }}"},
                {"name": "timeout", "value": 10},
                {"name": "allowed_updates", "value": '["message"]'}
            ]},
            "options": {"timeout": 15000, "bodyContentType": "json"}
        },
        "id": uuid.uuid4().hex[:16], "name": "getUpdates",
        "type": "n8n-nodes-base.httpRequest", "typeVersion": 4.2, "position": [250, 0]
    },
    {
        "parameters": {"jsCode": """\
const updates = $input.first().json.result || [];
const staticData = $getWorkflowStaticData('global');
let maxId = staticData.offset || 0;
const items = [];
for (const update of updates) {
  if (update.update_id > maxId) maxId = update.update_id;
  const msg = update.message;
  if (msg && msg.voice) {
    items.push({json: {
      update_id: update.update_id, chat_id: msg.chat.id,
      message_id: msg.message_id, voice_file_id: msg.voice.file_id,
      voice_duration: msg.voice.duration,
      mime_type: msg.voice.mime_type || 'audio/ogg',
      from_user: msg.from, text: msg.caption || '',
      timestamp: new Date(msg.date * 1000).toISOString()
    }});
  }
}
staticData.offset = maxId + 1;
if (items.length === 0) return [{ json: { _no_voice: true } }];
return items;"""},
        "id": uuid.uuid4().hex[:16], "name": "Procesar updates",
        "type": "n8n-nodes-base.code", "typeVersion": 2, "position": [500, 0]
    },
    {
        "parameters": {"conditions": {"options": {"caseSensitive": True, "typeValidation": "strict"},
            "conditions": [{"leftValue": "={{ $json._no_voice }}", "rightValue": True,
                "operator": {"type": "boolean", "operation": "equals"}}], "combinator": "and"}},
        "id": uuid.uuid4().hex[:16], "name": "Sin voz?",
        "type": "n8n-nodes-base.if", "typeVersion": 2, "position": [750, 0]
    },
    {
        "parameters": {
            "method": "POST",
            "url": "https://api.telegram.org/bot{}/getFile".format(BOT_TOKEN),
            "sendBody": True,
            "bodyParameters": {"parameters": [
                {"name": "file_id", "value": "={{ $json.voice_file_id }}"}
            ]},
            "options": {"bodyContentType": "json"}
        },
        "id": uuid.uuid4().hex[:16], "name": "getFile path",
        "type": "n8n-nodes-base.httpRequest", "typeVersion": 4.2, "position": [1000, 0]
    },
    {
        "parameters": {"jsCode": """\
const vd = $('Procesar updates').first().json;
const fi = $input.first().json;
if (!fi.result || !fi.result.file_path) throw new Error('No file_path');
return [{json: {
  instruction_text: vd.text || '',
  voice_file_url: 'https://api.telegram.org/file/bot""" + BOT_TOKEN + """/' + fi.result.file_path,
  file_path: fi.result.file_path, file_size: fi.result.file_size || 0,
  chat_id: vd.chat_id, message_id: vd.message_id,
  voice_duration: vd.voice_duration, from_user: vd.from_user,
  timestamp: vd.timestamp
}}];"""},
        "id": uuid.uuid4().hex[:16], "name": "Preparar payload",
        "type": "n8n-nodes-base.code", "typeVersion": 2, "position": [1250, 0]
    },
    {
        "parameters": {
            "method": "POST", "url": "http://localhost:8644/webhooks/trabajou-voice",
            "sendHeaders": True,
            "headerParameters": {"parameters": [
                {"name": "Content-Type", "value": "application/json"}
            ]},
            "sendBody": True, "bodyParameters": {"parameters": []},
            "options": {"bodyContentType": "json"}
        },
        "id": uuid.uuid4().hex[:16], "name": "Llamar Hermes",
        "type": "n8n-nodes-base.httpRequest", "typeVersion": 4.2, "position": [1500, 0]
    }
]

conn_map = {
    "Cada 30s": {"main": [[{"node": "getUpdates", "type": "main", "index": 0}]]},
    "getUpdates": {"main": [[{"node": "Procesar updates", "type": "main", "index": 0}]]},
    "Procesar updates": {"main": [[{"node": "Sin voz?", "type": "main", "index": 0}]]},
    "Sin voz?": {"main": [[], [{"node": "getFile path", "type": "main", "index": 0}]]},
    "getFile path": {"main": [[{"node": "Preparar payload", "type": "main", "index": 0}]]},
    "Preparar payload": {"main": [[{"node": "Llamar Hermes", "type": "main", "index": 0}]]},
    "Llamar Hermes": {"main": [[]]}
}

now = dt.datetime.now(dt.UTC).isoformat().replace("+00:00", "Z")
vid = str(uuid.uuid4())

conn = sqlite3.connect("/tmp/n8n-db.sqlite")

# Clean old
conn.execute("DELETE FROM workflow_entity WHERE id=?", (WF_ID,))
conn.execute("DELETE FROM workflow_history WHERE workflowId=?", (WF_ID,))

# Insert workflow_entity
conn.execute(
    "INSERT INTO workflow_entity (id, name, active, nodes, connections, settings, "
    "versionId, triggerCount, createdAt, updatedAt, isArchived, versionCounter, "
    "nodeGroups, activeVersionId) VALUES (?,?,1,?,?,?,?,0,?,?,0,1,?,?)",
    (WF_ID, WF_NAME, json.dumps(nodes), json.dumps(conn_map),
     '{"executionOrder":"v1"}', vid, now, now, '[]', vid)
)

# Insert workflow_history (all 11 columns)
conn.execute(
    "INSERT INTO workflow_history (versionId, workflowId, authors, createdAt, "
    "updatedAt, nodes, connections, name, autosaved, description, nodeGroups) "
    "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
    (vid, WF_ID, "", now, now, json.dumps(nodes), json.dumps(conn_map),
     None, 0, None, "[]")
)

conn.commit()
conn.close()
print("OK: {} nodes w/ history".format(len(nodes)))
