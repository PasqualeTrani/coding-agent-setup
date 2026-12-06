.DEFAULT_GOAL := help

command := $(firstword $(MAKECMDGOALS))
export WORKFLOW_BRANCH := $(word 2,$(MAKECMDGOALS))
# Preserve dollar signs and quotes in messages passed on the command line.
ifneq ($(origin m),undefined)
override m := $(value m)
export m
endif

ifneq ($(word 3,$(MAKECMDGOALS)),)
$(error Use one workflow command and at most one branch name)
endif

ifneq ($(filter new_branch new_worktree integrate,$(command)),)
.PHONY: $(command)
$(command):
	@.starter-tools/bin/python scripts/workflow.py $@ "$$WORKFLOW_BRANCH"

# Make treats the positional branch name as a second goal.
.SUFFIXES:
.DEFAULT: ; @:
else
ifneq ($(WORKFLOW_BRANCH),)
$(error Only new_branch, new_worktree and integrate accept a branch argument)
endif
.PHONY: help setup commit-push
help:
	@printf '%s\n' 'make setup' 'make new_branch <name>' 'make new_worktree <name>' 'make commit-push [m="type: message"]' 'make integrate [main|quality|development] (defaults to the starting branch)'

setup:
	@python3 scripts/setup.py

commit-push:
	@.starter-tools/bin/python scripts/workflow.py commit-push
endif
