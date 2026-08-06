#!/usr/bin/env python3
"""Inspect n8n DB to understand workflow structure for creating Trabajou workflow."""
import sqlite3, json

conn = sqlite3.connect("/tmp/n8n-db.sqlite")

# Check workflow_history schema
print("=== workflow_history columns ===")
schema = conn.execute("PRAGMA table_info(workflow_history)").fetchall()
for s in schema:
    print("  {} ({})".format(s[1], s[2]))

# Active workflow
row = conn.execute(
    "SELECT id, name, nodes, connections, settings, versionId, activeVersionId "
    "FROM workflow_entity WHERE active=1 LIMIT 1"
).fetchone()

wf_id, wf_name, nodes_json, conns_json, settings, versionId, activeVersionId = row
nodes = json.loads(nodes_json)
connections = json.loads(conns_json)

print("\n=== Workflow: {} ===".format(wf_name))
print("id: {}".format(wf_id))
print("versionId: {}".format(versionId))
print("activeVersionId: {}".format(activeVersionId))
print("settings: {}".format(settings))

print("\nNodes:")
for n in nodes:
    name = n.get('name', '?')
    ntype = n.get('type', '?')
    nid = n.get('id', '?')
    print("  [{}] {} ({})".format(ntype, name, nid[:20] if nid else '?'))
    params = n.get('parameters', {})
    if 'jsCode' in params:
        print("    jsCode length: {}".format(len(params['jsCode'])))
    elif params:
        ps = json.dumps(params)
        print("    params: {}".format(ps[:200]))

print("\nConnections:")
print(json.dumps(connections, indent=2)[:500])

# Check history
print("\n=== workflow_history ===")
hist = conn.execute(
    "SELECT versionId, nodes, connections FROM workflow_history WHERE workflowId=? ORDER BY createdAt DESC LIMIT 1",
    (wf_id,)
).fetchone()
if hist:
    hnodes = json.loads(hist[1])
    print("  versionId: {}".format(hist[0]))
    print("  nodes: {}".format(len(hnodes)))
    print("  connections (first 200): {}".format(hist[2][:200]))
else:
    print("  No history found!")

conn.close()
