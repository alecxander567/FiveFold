"""Project configuration package.

PyMySQL is used as the MySQL driver instead of mysqlclient because it is pure
Python and installs cleanly on Windows without C build tools. Django imports
the driver as ``MySQLdb``, so it is registered under that name here.
"""

import pymysql

pymysql.install_as_MySQLdb()
