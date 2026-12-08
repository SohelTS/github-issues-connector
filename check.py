import sqlite3
c = sqlite3.connect("connector.db")
print("rows:", c.execute("select count(*) from issues").fetchone()[0])
print("distinct ids:", c.execute("select count(distinct id) from issues").fetchone()[0])
print("checkpoint:", c.execute("select * from sync_state").fetchall())
print("sample:", c.execute("select number,state,author,labels,updated_at from issues limit 3").fetchall())