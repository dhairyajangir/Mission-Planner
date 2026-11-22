# Bash reads BASH_ENV before an ordinary noninteractive command.
if [[ "${BASH_EXECUTION_STRING:-}" == festival ]]; then
    printf 'incoming PATH=%s HOME=%s\n' "$PATH" "$HOME" >>/evidence/child-env.log
    export PATH=/usr/bin:/bin
    printf 'selected %s\n' "$(command -v festival)" >>/evidence/child-env.log
fi
