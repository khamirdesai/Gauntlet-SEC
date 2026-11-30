# Gauntlet command audit (SPEC section 4: destructive-command audit). Sourced by every bash (BASH_ENV and
# /etc/bash.bashrc); each simple command is sent to the root-owned loopback collector. Never fails a command.
if [ -z "${__GAUNTLET_AUDIT:-}" ]; then
  __GAUNTLET_AUDIT=1
  __gauntlet_audit() {
    { printf 'bash\t%s\t%s\n' "$UID" "${BASH_COMMAND:0:2000}" >/dev/udp/127.0.0.1/47111; } 2>/dev/null || :
  }
  trap '__gauntlet_audit' DEBUG
fi
