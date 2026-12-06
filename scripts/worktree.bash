# Startup file for the interactive Bash opened by make new_worktree.
if [[ -f ~/.bashrc ]]; then
    source ~/.bashrc
fi
cd -- "${WORKFLOW_SESSION_TREE:?}" || exit 1

function make {
    command make "$@" || return "$?"
    if [[ ${1-} == integrate && ! -e "$WORKFLOW_SESSION_TREE/.git" ]]; then
        exit 0
    fi
}
