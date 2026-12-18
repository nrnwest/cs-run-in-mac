.PHONY: help status stop kill

help:
	@echo "make status  Показати процеси Wine, Windows Steam, CS 1.6, CS2 і CS Mac"
	@echo "make stop    Надіслати SIGTERM цим процесам поточного користувача"
	@echo "make kill    Примусово завершити ці процеси (SIGKILL)"
	@echo "make help    Показати цю довідку"

status stop kill:
	@python3 -I -B scripts/processes.py $@
