---
card_label: Admin Portal
card_icon: fa-solid fa-screwdriver-wrench
related:
  - ari_guide
---

# Admin Portal

The Admin Portal configures the infrastructure ARI uses. A profile can be
correctly installed on a cluster and still be unusable in ARI if its
filesystem, database, or queue connection is not correctly exposed to the ARI
server.

## Connection model

Most remote integrations follow the same sequence:

1. define or migrate a machine in Manage SSH;
2. authenticate and validate the remote resource;
3. create a stable local representation on the ARI server;
4. test the final HTTP, filesystem, database, or forwarded-port behavior;
5. save the definition and monitor it.

The local representation is either:

- an SSHFS mount point for a remote directory;
- a localhost port forwarding to a database;
- a localhost port forwarding to an APERO queue dashboard.

## First-time setup order

Use the Admin Portal's First Time Guide in this dependency order:

1. **Manage SSH Machines.** Define or migrate destinations and jump
   machines. Set up jump machines first, authorize the public keys, verify
   host trust, and finish with an unattended test from this ARI server.
2. **SSHFS Mounts, when remote files are used.** Select an already-tested
   machine and set the local mount directory on this server.
3. **Database Setup.** Create local databases or select a tested SSH machine
   for a remote database tunnel. Set forwarding ports locally on this server.
4. **APERO Profiles.** Configure profiles after their filesystem and database
   dependencies are ready, then test paths and database tables.
5. **APERO Queue Setup, when a remote queue GUI is used.** Select a tested
   machine and link each queue to its APERO profile.
6. **Science Groups, User DB Access, checks, and optional services.** Add
   access controls and background products only after the underlying profile
   connections pass their tests.

After Server Sync, the SSH definitions and machine links can arrive on the
new server, but key readability, host trust, and unattended-test results do
not sync. Open Manage SSH first on the receiving server; the guide does not
mark machine setup complete until every managed machine passed there.

## Detailed setup guides

| Guide | Admin page |
| --- | --- |
| [Manage SSH](manage_ssh) | Define machines, migrate existing access, test jump routes, and activate synced settings locally. |
| [SSHFS management](sshfs) | Expose remote APERO directories as local paths. |
| [Database setup](database_setup) | Reach a remote MySQL/MariaDB service through SSH. |
| [APERO Queue setup](queue_setup) | Reach and monitor a remote APERO queue GUI. |
| [Diagnostics](diagnostics) | Collect read-only reports and grant temporary profile-scoped access. |

Additional Admin Portal page guides are placeholders for later expansion.
