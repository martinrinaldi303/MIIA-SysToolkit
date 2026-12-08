#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
miia_no_args "$@"
miia_require lsblk

cols_new="NAME,PATH,TYPE,SIZE,FSTYPE,LABEL,MOUNTPOINTS,MODEL,TRAN,RO,RM,HOTPLUG"
cols_old="NAME,PATH,TYPE,SIZE,FSTYPE,LABEL,MOUNTPOINT,MODEL,TRAN,RO,RM,HOTPLUG"
lsblk -J -e 1,7 -o "$cols_new" 2>/dev/null || lsblk -J -e 1,7 -o "$cols_old"
