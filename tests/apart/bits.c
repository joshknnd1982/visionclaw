#include <stdio.h>
#include <stdlib.h>
#include <string.h>
/* Known source, for tests/live_goose.py, held out: the bits of a number. Written before anything was run on it. */
__declspec(noinline) unsigned turned(unsigned n) {
	unsigned result = 0;
	for (int i = 0; i < 8; i++) { result = (result << 1) | (n & 1); n >>= 1; }
	return result;
}
__declspec(noinline) int ones(unsigned n) { int count = 0; while (n) { count += n & 1; n >>= 1; } return count; }
__declspec(noinline) void show(unsigned n) {
	for (int i = 7; i >= 0; i--) putchar(n >> i & 1 ? '1' : '0');
	putchar('\n');
}
int main(int argc, char **argv) {
	unsigned number;
	if (argc != 3) { puts("Use: bits show|turn|count NUMBER"); return 1; }
	number = (unsigned)atoi(argv[2]);
	if (number > 255) { printf("%u is more than one byte.\n", number); return 2; }
	if (!strcmp(argv[1], "show")) show(number);
	else if (!strcmp(argv[1], "turn")) printf("%u, in hex %02x\n", turned(number), turned(number));
	else if (!strcmp(argv[1], "count")) printf("%d ones, %s\n", ones(number), ones(number) % 2 ? "odd" : "even");
	else { puts("Unknown word."); return 3; }
	return 0;
}
