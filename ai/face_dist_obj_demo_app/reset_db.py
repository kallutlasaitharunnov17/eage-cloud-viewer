from db.db import init_db, drop_tables

drop_tables()
init_db()
print("Database cleared successfully and schema updated")
