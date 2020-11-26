#!/bin/bash

WORDPRESS_WEBDIR="/var/www/html"
BACKUP_TARGET="/backups"
TODAY=`date '+%Y%m%d'`
ES_BASE="http://elasticsearch.logging:9200"
ES_INDEX=faillog
NOW=$(($(date +'%s * 1000 + %-N / 1000000')))
ES_HEADER="Content-type: application/json"

# step 1: dump DB
mysqldump -u $WORDPRESS_DB_USER -p$WORDPRESS_DB_PASSWORD -h $WORDPRESS_DB_HOST $WORDPRESS_DB_NAME > /tmp/dbdump.sql
STATE=$?
if test $STATE -ne 0
then
    # send error message to ES
    MSG = "Backup of SQL database for site $WORDPRESS_DB_NAME has FAILED"
    curl -X POST -H "$ES_HEADER" -d '{"timestamp": "'"${NOW}"'", "message": "'"${MSG}"'"}' "$ES_BASE/$ES_INDEX/message"
    exit 1
fi
tar -zcf $BACKUP_TARGET/$WORDPRESS_DB_NAME-dbdump-$TODAY.tar.gz /tmp/dbdump.sql
STATE=$?
if test $STATE -ne 0
then
    # send error message to ES
    MSG = "Backup of SQL database for site $WORDPRESS_DB_NAME has FAILED"
    curl -X POST -H "$ES_HEADER" -d '{"timestamp": "'"${NOW}"'", "message": "'"${MSG}"'"}' "$ES_BASE/$ES_INDEX/message"
    exit 1
fi

# delete temporary DB dump file
rm -f /tmp/dbdump.sql

# step 2: create tarball of web documents etc
tar -zcf $BACKUP_TARGET/$WORDPRESS_DB_NAME-sitedump-$TODAY.tar.gz $WORDPRESS_WEBDIR
STATE=$?
if test $STATE -eq 2
then
    # send error message to ES
    MSG="Backup of web root for site $WORDPRESS_DB_NAME has FAILED"
    curl -X POST -H "$ES_HEADER" -d '{"timestamp": "'"${NOW}"'", "message": "'"${MSG}"'"}' "$ES_BASE/$ES_INDEX/message"
    exit 1
fi

# step 3: done
echo Done.
# send success message to ES
MSG="Backup of Wordpress site $WORDPRESS_DB_NAME has SUCCEEDED"
curl -X POST -H "$ES_HEADER" -d '{"timestamp": "'"${NOW}"'", "message": "'"${MSG}"'"}' "$ES_BASE/$ES_INDEX/message"
exit 0



