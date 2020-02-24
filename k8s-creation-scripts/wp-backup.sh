#!/bin/bash
BACKUPDIR=/backups/lobby-megavegas-backups
cd /var/www/html/wp-content/ai1wm-backups
# do the backup
wp ai1wm backup --path=/var/www/html
# sync backups to /backups dir (and then to remote storage)
rsync -av --delete /var/www/html/wp-content/ai1wm-backups $BACKUPDIR
# now curate source backups dir & delete old files
find . -type f -path "*.wpress" -mtime +30 -exec rm -f {} \;
# all done

