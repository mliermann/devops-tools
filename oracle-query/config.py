username = 'panto_grafana'
password = 'Pl_1873!'
# host IP is 10.65.155.31
# DSN PantoStb
dsn = 'PantoStb/pdborcl'
#dsn = '10.65.155.31/pdborcl'
port = 1521
encoding = 'UTF-8'

cnxn = pyodbc.connect('DRIVER={Devart ODBC Driver for Oracle};Direct=True;Host=PantoStb;Service Name=pdborcl;User ID=panto_grafana;Password=Pl_1873!')

DB1.Url=jdbc:oracle:thin:@PantoStb:1521:pdborcl
DB1.User=panto_grafana
DB1.Password=Pl_1873!
