
MAKEFLAGS += --no-print-directory

TOOLDIRS := $(filter-out tools/agbcc tools/banim-studio,$(wildcard tools/*))

.PHONY: all $(TOOLDIRS) clean

all: $(TOOLDIRS)

$(TOOLDIRS):
	@$(MAKE) -C $@

clean:
	@$(foreach tooldir,$(TOOLDIRS),$(MAKE) clean -C $(tooldir);)
