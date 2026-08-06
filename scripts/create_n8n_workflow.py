#!/usr/bin/env python3
"""
Create n8n workflow: Trabajou - Voz a Instrucciones v2
Simpler: polls Telegram → sends audio URL to Hermes → Hermes transcribes + processes.
"""
import sqlite3, json, uuid, datetime as dt

BOT_TOKEN = "8631426003:AAHrmEzSWDNBcDkwWnA3c__qgkpg4UzegT8"

WF_ID = "trabajou-voice"
WF_NAME = "Trabajou — Voz a Instrucciones"

# === Nodes ===
nodes = [
    # Node 0: Schedule Trigger (30s)
    {
        "parameters": {
            "rule": {
                "interval": [{"field": "seconds", "secondsInterval": 30}]
            }
        },
        "id": uuid.uuid4().hex[:16],
        "name": "Cada 30s",
        "type": "n8n-nodes-base.scheduleTrigger",
        "typeVersion": 1.2,
        "position": [0, 0]
    },
    # Node 1: HTTP Request → getUpdates
    {
        "parameters": {
            "method": "POST",
            "url": "https://api.telegram.org/bot{}/getUpdates".format(BOT_TOKEN),
            "sendBody": True,
            "bodyParameters": {
                "parameters": [
                    {
                        "name": "offset",
                        "value": "={{ $getWorkflowStaticData('global').offset || 0 }}"
                    },
                    {"name": "timeout", "value": 10},
                    {"name": "allowed_updates", "value": "[\"message\"]"}
                ]
            },
            "options": {
                "timeout": 15000,
                "bodyContentType": "json"
            }
        },
        "id": uuid.uuid4().hex[:16],
        "name": "getUpdates",
        "type": "n8n-nodes-base.httpRequest",
        "typeVersion": 4.2,
        "position": [250, 0]
    },
    # Node 2: Code node → extract voice + get file URLs
    {
        "parameters": {
            "jsCode": """\
// Extract voice messages, update offset, get file URLs
const updates = $input.first().json.result || [];
const staticData = $getWorkflowStaticData('global');

let maxId = staticData.offset || 0;
const items = [];

for (const update of updates) {
  if (update.update_id > maxId) {
    maxId = update.update_id;
  }
  const msg = update.message;
  if (msg && msg.voice) {
    // Construct the payload for Hermes
    items.push({
      json: {
        update_id: update.update_id,
        chat_id: msg.chat.id,
        message_id: msg.message_id,
        voice_file_id: msg.voice.file_id,
        voice_duration: msg.voice.duration,
        mime_type: msg.voice.mime_type || 'audio/ogg',
        from_user: msg.from,
        text: msg.caption || '',
        // Hermes will resolve: getFile + download + transcribe
        timestamp: new Date(msg.date * 1000).toISOString()
      }
    });
  }
}

staticData.offset = maxId + 1;

if (items.length === 0) {
  // Return a dummy item so the IF node can short-circuit
  return [{ json: { _no_voice: true } }];
}
return items;
"""},
        "id": uuid.uuid4().hex[:16],
        "name": "Procesar updates",
        "type": "n8n-nodes-base.code",
        "typeVersion": 2,
        "position": [500, 0]
    },
    # Node 3: IF → filter out dummy item
    {
        "parameters": {
            "conditions": {
                "options": {
                    "caseSensitive": True,
                    "typeValidation": "strict"
                },
                "conditions": [
                    {
                        "leftValue": "={{ $json._no_voice }}",
                        "rightValue": True,
                        "operator": {
                            "type": "boolean",
                            "operation": "equals"
                        }
                    }
                ],
                "combinator": "and"
            }
        },
        "id": uuid.uuid4().hex[:16],
        "name": "Sin voz?",
        "type": "n8n-nodes-base.if",
        "typeVersion": 2,
        "position": [750, 0]
    },
    # Node 4: HTTP Request → getFile to resolve file_path
    {
        "parameters": {
            "method": "POST",
            "url": "https://api.telegram.org/bot{}/getFile".format(BOT_TOKEN),
            "sendBody": True,
            "bodyParameters": {
                "parameters": [
                    {"name": "file_id", "value": "={{ $json.voice_file_id }}"}
                ]
            },
            "options": {
                "bodyContentType": "json"
            }
        },
        "id": uuid.uuid4().hex[:16],
        "name": "getFile path",
        "type": "n8n-nodes-base.httpRequest",
        "typeVersion": 4.2,
        "position": [1000, 0]
    },
    # Node 5: Code node → merge file_path into payload for Hermes
    {
        "parameters": {
            "jsCode": """\
// Merge file_path from getFile into the original voice message payload
const voiceData = $('Procesar updates').first().json;
const fileInfo = $input.first().json;

if (!fileInfo.result || !fileInfo.result.file_path) {
  throw new Error('No file_path from Telegram getFile');
}

return [{
  json: {
    instruction_text: voiceData.text || '',
    voice_file_url: 'https://api.telegram.org/file/bot""" + BOT_TOKEN + """/' + fileInfo.result.file_path,
    file_path: fileInfo.result.file_path,
    file_size: fileInfo.result.file_size || 0,
    chat_id: voiceData.chat_id,
    message_id: voiceData.message_id,
    voice_duration: voiceData.voice_duration,
    from_user: voiceData.from_user,
    timestamp: voiceData.timestamp
  }
}];
"""},
        "id": uuid.uuid4().hex[:16],
        "name": "Preparar payload",
        "type": "n8n-nodes-base.code",
        "typeVersion": 2,
        "position": [1250, 0]
    },
    # Node 6: HTTP Request → send to Hermes webhook
    {
        "parameters": {
            "method": "POST",
            "url": "http://localhost:8644/webhooks/trabajou-voice",
            "sendHeaders": True,
            "headerParameters": {
                "parameters": [
                    {"name": "Content-Type", "value": "application/json"}
                ]
            },
            "sendBody": True,
            "bodyParameters": {
                "parameters": []
            },
            "options": {
                "bodyContentType": "json"
            }
        },
        "id": uuid.uuid4().hex[:16],
        "name": "Llamar Hermes",
        "type": "n8n-nodes-base.httpRequest",
        "typeVersion": 4.2,
        "position": [1500, 0]
    }
]

# === Connections ===
conn_map = {}
for n in nodes:
    nm = n["name"]
    idx = nodes.index(n)
    # Determine next connection
    if nm == "Cada 30s":
        conn_map[nm] = {"main": [[{"node": "getUpdates", "type": "main", "index": 0}]]}
    elif nm == "getUpdates":
        conn_map[nm] = {"main": [[{"node": "Procesar updates", "type": "main", "index": 0}]]}
    elif nm == "Procesar updates":
        conn_map[nm] = {"main": [[{"node": "Sin voz?", "type": "main", "index": 0}]]}
    elif nm == "Sin voz?":
        # true branch → stop (we found dummy), false branch → getFile
        conn_map[nm] = {
            "main": [
                [],  # true: stop
                [{"node": "getFile path", "type": "main", "index": 0}]  # false: continue
            ]
        }
    elif nm == "getFile path":
        conn_map[nm] = {"main": [[{"node": "Preparar payload", "type": "main", "index": 0}]]}
    elif nm == "Preparar payload":
        conn_map[nm] = {"main": [[{"node": "Llamar Hermes", "type": "main", "index": 0}]]}
    elif nm == "Llamar Hermes":
        conn_map[nm] = {"main": [[]]}

# === Insert ===
now = dt.datetime.utcnow().isoformat()
vid = str(uuid.uuid4())

conn = sqlite3.connect("/tmp/n8n-db.sqlite")

# Remove existing if any
conn.execute("DELETE FROM workflow_entity WHERE id=?", (WF_ID,))

conn.execute(
    """INSERT INTO workflow_entity 
    (id, name, active, nodes, connections, settings, versionId, triggerCount, 
     createdAt, updatedAt, isArchived, versionCounter, nodeGroups, activeVersionId)
    VALUES (?, ?, 1, ?, ?, '{"executionOrder":"v1"}', ?, 0, ?, ?, 0, 1, '[]', NULL)""",
    (WF_ID, WF_NAME, json.dumps(nodes), json.dumps(conn_map), vid, now, now)
)

conn.commit()
conn.close()

print("OK: {} ({})".format(WF_NAME, WF_ID))
print("  {} nodes".format(len(nodes)))
print("  versionId: {}".format(vid))
