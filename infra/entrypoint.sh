#!/bin/bash
if [ -f /tmp/id_rsa.pub ]; then
    cat /tmp/id_rsa.pub > /root/.ssh/authorized_keys
    chown root:root /root/.ssh/authorized_keys
    chmod 600 /root/.ssh/authorized_keys
fi
exec /usr/sbin/sshd -D
