---
card_label: Manage SSH
card_icon: fa-solid fa-server
---

# Manage SSH

Manage SSH defines the **machines that ARI connects to**. SSHFS mounts,
database tunnels, and APERO queues select those definitions instead of each
maintaining their own host alias and private-key choice.

**This ARI server** means the machine and operating-system account running
the ARI web process. Setup actions run there, not on the computer displaying
the browser. The page identifies that server above the machine list.

## Page workflow

The machine table is the main view. The two buttons below it open focused
overlays:

- **Add new machine manually** opens an empty machine definition. Save it
   to continue into local setup.
- **Add new machine from SSH config** lists concrete aliases found in this
   server's user and system SSH configuration, including `Include` files.
   Select an alias to preview its destination, jump chain, and candidate keys
   before explicitly importing it. Discovery does not execute SSH commands
   or `Match exec` rules, and wildcard patterns are not offered as machines.

**Edit** opens the definition overlay. **Set up** opens an ordered local
setup overlay: local key, remote-host verification, authorization, then
unattended testing. Only one step is shown at a time; use Continue and Back
or select the numbered step tabs. If a readable key is already installed,
step 1 says to keep it and continue, rather than asking you to create one.
If a jump machine is configured, its setup is linked at the top.

Commands and SSH output use separate, labelled console blocks. In step 3,
the remote-administrator commands are an alternative to automatic public-key
installation, not another task after testing. They **add authorization**;
they do not remove it. Step 4 shows test output and, separately, an optional
command to run in a terminal on the ARI server.

The **Currently used** column shows round **M**, **D**, and **Q** links for
managed-machine references in mounts, database tunnels, and queues. Hover
to see the linked definition names. Each link opens its corresponding
admin page; create or change machine links there, not on Manage SSH.
An imported legacy alias is not automatically a managed consumer link:
select its managed machine on the relevant consumer page after testing.

## Terms and columns

| Term | Meaning |
| --- | --- |
| Machine | A reusable SSH destination, including its login account. Several mounts or tunnels can select the same machine. |
| Machine alias | A stable name such as `sctitan`. ARI creates a separate alias such as `ari-sctitan` in its own protected SSH configuration. It does not replace your existing `sctitan` alias. Changing the name creates a different definition; edit the existing name to update a machine. |
| Destination | The remote username, actual hostname, and SSH service port. For example, `spirou-client@titan.astro.umontreal.ca:5822`. |
| Hostname | The destination DNS name or IP address, not the friendly machine alias. An internal hostname can be reachable through a jump machine. |
| Remote user | The account used on the destination. It can differ from both your ARI login and the operating-system account running ARI. |
| SSH port | The destination SSH daemon's port, commonly `22` or a site-specific value such as `5822`. It is not a MySQL, database-forwarding, or queue-dashboard port. |
| Jump machine | An intermediary machine ARI connects through before reaching the destination. Leave it empty for a direct connection. |
| This server | Local key readiness and the timestamp/result of this ARI server's most recent test. It is not the other ARI server's status. |
| Currently used | M means mounts, D means database tunnels, and Q means queues. Only actual managed-machine links are counted. Click a badge to open that setup page. |
| Actions | Edit the shared definition, configure access locally, run diagnostics, or delete an unused machine. A linked machine cannot be deleted until its consumers and jump dependencies are changed. |

Help icons beside the page's columns and fields show short definitions on
hover, keyboard focus, or tap. Press Escape to dismiss a description.

## Jump machines

A jump machine is also called a **jump host**, **gateway**, or **bastion**.
It is useful when the ARI server can reach a gateway, but cannot connect
directly to an internal data machine.

For example:

```text
ARI server -> Venus as cook -> Titan as spirou-client
```

Create a `venus` machine with no jump machine. Create `sctitan` with Titan's
hostname and account, and select `venus` as its jump machine. **Configure,
authorize, trust, and test Venus first.** Then configure and test Titan.

These are two separate SSH authentications. A key authorized for `cook` on
Venus does not automatically authorize `spirou-client` on Titan. Each
machine definition has its own local credential. Private keys remain on
the ARI server; they do not need to be copied onto Venus to reach Titan.

Jump chains are supported. Missing jump definitions and circular routes
are rejected. An imported custom `ProxyCommand`, or a complex jump syntax
that cannot be represented safely, requires manual administrator review;
ARI does not silently replace it with a direct connection.

## Keys and host trust are different

### Which computer holds the key?

| Location | Role |
| --- | --- |
| Browser computer | Displays ARI. Its files are not automatically available to the ARI web process. You can use any browser computer without moving keys between them. |
| ARI server and operating-system account | The SSH client. This is where the private key must live and where setup commands execute. The overlay names this account and host and shows its managed private-key path. |
| Remote account | The login destination, possibly through jump machines. It authorizes the public key. It does not need ARI's private key. |

For new access, choose **Create a new key on ARI**. ARI runs `ssh-keygen`
on its own server and stores a dedicated Ed25519 key pair there. No file
selection or local terminal command on the browser computer is required.
If the migrated key already works, keep it and continue instead.

For existing access, expand **Reuse a key already on the ARI server**.
Select a discovered private key or enter its server-side path, then choose
**Use this server-side key**. Candidates are limited to the ARI account's
SSH directory and ARI key directories. ARI validates and copies the key;
its original file remains unchanged. This option transfers no private-key
content through the browser.

**Advanced: upload a key from the browser computer** is different. That
file picker reads the browser computer's filesystem. It is only for an
intentional HTTPS transfer of an existing private key to ARI. Selecting a
file does not upload it until you choose **Transfer selected key to ARI**.
Replacing an existing managed key requires confirmation and can require
reauthorizing the new public key on the remote account.

**Your private key** proves your remote login identity. Keep it secret on
the ARI server. **Your public key** is safe to provide to the remote account
administrator and must be authorized for the exact remote account.

**The remote host key** proves the server's identity to ARI. Its fingerprint
is what SSH asks you to verify on first contact. Compare that fingerprint
with a trusted administrator or a known-good existing connection before
accepting it. A changed host key is a security event to investigate, not a
reason to disable host-key checking or delete saved entries blindly.

Each machine's **Set up** actions include:

| Action | What happens |
| --- | --- |
| Create a new key on ARI | Runs `ssh-keygen` on ARI to generate a dedicated Ed25519 key pair. It refuses to overwrite an existing key. Generated keys have no passphrase for unattended use. |
| Use this server-side key | Validates and copies the selected existing private key on ARI without changing its source or sending private contents to the browser. |
| Transfer selected key to ARI | The advanced browser-upload option. Transfers only the deliberately selected browser-side file over HTTPS. Unreadable or encrypted keys are rejected without replacing the current key. |
| Verify the remote host from ARI | Opens a connection from ARI so you can verify the remote host fingerprint. This updates ARI's trust file; it does not install your public login key remotely. A successful password login is not proof of unattended access. |
| Install ARI public key on the remote account | Runs `ssh-copy-id` from ARI. You may need the named remote account's password or MFA approval. Only the public key is installed. Skip this if the migrated key already works. |
| Start a reusable login session on ARI | The optional password/MFA reuse control. Creates an authenticated session on ARI; it does not save passwords or permanently bypass MFA. Renew it after expiry or disconnection. |
| Test access from ARI without prompts | Runs noninteractive jump-chain, SSH and SFTP checks using this server's actual managed settings and credentials. Test the final mount, database, or queue separately afterward. |

Browser credential entry and interactive sessions require HTTPS, except
when accessing ARI through localhost. Password and MFA responses are used
for the current interactive session, not stored as synced settings.

When HTTPS or a localhost tunnel is unavailable, choose **Manual setup
commands**. The overlay follows the jump chain from the first intermediary
to the destination. For each machine it labels commands that run on the ARI
server as the ARI operating-system account, and commands that run on the
remote machine as that remote account. Copy one command at a time, complete
the jump machine, then continue to the destination. The public-key commands
contain no private-key content. Manual host verification still requires
comparing the fingerprint with a trusted source.

### When authorization must happen elsewhere

Some sites prohibit password login or manage SSH public keys centrally.
The setup panel identifies the **remote account** and provides public-key
authorization commands labelled **Run on remote machine as ...**.
Run those through an existing trusted login or ask that account's
administrator to do so. Do not run them in the ARI server's account instead.

For Alliance, register the public key in **CCDB**, subject to the site's
policy; do not assume that editing a login node's `authorized_keys` works.

The separate **Run on this ARI server** command uses ARI's isolated SSH
configuration. Copy it exactly: a bare `ssh ari-sctitan` does not normally
know where ARI's configuration lives.

## Interactive-login reuse and MFA

**Reuse interactive login (MFA / Duo)** enables OpenSSH multiplexing:
an authenticated master connection can carry later channels without
another full login. ARI configures a 12-hour persistence period after the
last channel closes. Site policy or a network interruption can end it sooner.

This is not stored password authentication and does not make MFA disappear
after a reboot. If the master is gone, an administrator must authenticate
again unless the site grants unattended access.

For database and queue tunnels that need to reuse an MFA master, choose
their **Simple / docs-style** tunnel mode. The APERO-managed tunnel mode
uses its own control socket and can require separate authentication.

## Reading the tests

Tests run from the ARI server, using the same managed machine definition
as the consumers. Jump machines are checked before the destination.

| Stage or result | Meaning and next step |
| --- | --- |
| Needs local key | This ARI server has no readable managed private key. Import a valid key or generate and authorize a dedicated one. |
| Not tested on this server | A definition exists, but this server has no current saved diagnostic result. This is normal after sync. |
| Key | Checks whether the local private key can be read without an interactive passphrase. A libcrypto error is a local key-format problem, before remote authorization. |
| DNS | The SSH destination could not be resolved. Check the actual hostname and the route through any jump machine. |
| Network | A connection timed out or could not be established. Check routing, VPN requirements, firewall policy, and SSH ports. |
| Host trust | The destination's host key is not trusted locally. Use host verification, checking the fingerprint through a trusted source. |
| Host changed | The server identity differs from the saved one. Stop and verify the change with the administrator. |
| Authentication | Checks noninteractive login as the configured remote user. Permission denied usually means the wrong account, missing public-key authorization, or required interactive authentication. |
| SFTP | Checks the destination's SFTP subsystem, which SSHFS needs. Shell login can work while SFTP is disabled. A database-only account may legitimately lack SFTP. |
| Passed / Failed with a timestamp | The saved result of the last test here, not a continuous guarantee that the connection or an MFA master is still alive. |

The diagnostic output identifies the machine where a failure occurred.
For example, a Venus host-trust failure is not a Titan key failure.
Click the timestamped **Failed** or **Passed** status to open its saved
verbose log. Failed tests also open the log automatically. **Copy log**
copies the report for troubleshooting. Tests now capture SSH/SFTP `-vvv`
output, executed commands, exit codes, and partial output when a command
times out. Older saved results remain readable; rerun Test to collect the
expanded trace. These noninteractive logs contain no private-key contents
or password responses, but can reveal account names, hostnames, and paths;
review them before sharing outside your team.

Changing a definition or importing a replacement credential invalidates
saved local results. Test again after any setup change.

Connection tests run as background diagnostics and the browser polls for
completion, avoiding reverse-proxy request deadlines for slow jump routes.
If an API request instead returns an HTML error or login page, ARI reports
the HTTP status/action or session-expiry message rather than a JSON parser
error. Unexpected backend failures include a reference recorded with the
traceback in the ARI server log. A proxy error is not proof of SSH success
or failure: check that server/proxy error first, then rerun the test.

**Test the consumer too.** SSH/SFTP success does not prove that `/cosmos99`
exists, that the account can read it, that a database service is accepting
connections, or that `apero_queue.py gui` is running. Use the mount,
database, or queue page to test its resource after machine access works.

## Migrate a working old ARI server

You do not need to regenerate its working keys or start over.

1. Open Manage SSH **on the old server**, then choose **Add new machine
   from SSH config**.
2. Select an existing alias from the discovered list. Review the resolved
   host, username, port, jump chain, and candidate
   key validation results. Existing mount-specific ARI key overrides are
   included, not just keys named in the user's SSH configuration.
3. Explicitly approve copying existing validated private keys locally.
   Optionally approve reuse of matching trusted host keys from that same
   server. Import the machine and jump chain.
4. Test the imported machine using ARI's isolated configuration.
5. Link existing consumers to it on SSHFS Management, Database Setup, or
   APERO Queue Setup. Original user aliases and original key
   files are untouched. Linking updates saved consumer definitions; it does
   not restart live mounts or tunnels. A future restart uses the new link.

An agent-only credential cannot be recovered as a private key from the
agent. Encrypted or unreadable files cannot be cloned into unattended
credentials automatically. In these cases, securely import a usable key,
or generate a dedicated key and authorize its public half. Migration
reports the problem instead of generating replacement keys silently.

Direct-host mounts without an existing alias can be added manually as a
machine using their current hostname and remote account, then linked without
recreating the mount itself.

## Sync to another ARI server

Enable **SSH machines** and the relevant consumer categories in Server
Sync. Queue definitions have their own **APERO queue definitions** category.

| Shared between servers | Remains local to each ARI server |
| --- | --- |
| Machine names, destination host/user/port, jump relationships, interactive-reuse setting | Managed private keys, trusted host keys, active SSH master sockets, diagnostic results |
| Selected machine on mounts, database tunnels and queues; remote resource settings | Local mount directories and forwarded ports |

The legacy **SSH keys** category does not transfer managed-machine private
keys. After sync, use **Local Setup > Manage SSH** on the receiving server:
configure jump-machine credentials first, verify host fingerprints,
authorize that server's public keys, and test again. A successful old-server
test is never copied as proof that the new server can connect.

Choose the receiving server's local mount directories and free forwarding
ports on the consumer pages. Never mount onto `.` from your home directory:
use a dedicated empty absolute directory.

## Related guides

- [SSHFS management](sshfs)
- [Database setup](database_setup)
- [APERO Queue setup](queue_setup)