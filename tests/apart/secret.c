#include <stdio.h>
#include <string.h>
/* Known source, for tests/live_goose.py: letters moved along by a key word, and back. */
__declspec(noinline) char moved(char c, int by) { char base = c >= 'a' && c <= 'z' ? 'a' : c >= 'A' && c <= 'Z' ? 'A' : 0; return base ? (char)(base + (c - base + by + 26) % 26) : c; }
int main(int argc, char **argv) {
	int back, at = 0; size_t n;
	if (argc != 4 || (strcmp(argv[1], "hide") && strcmp(argv[1], "show")) || !(n = strlen(argv[2]))) { puts("Use: secret hide|show KEY TEXT"); return 1; }
	back = argv[1][0] == 's';
	for (const char *p = argv[3]; *p; p++) { int by = (argv[2][at % n] | 32) - 'a'; char c = moved(*p, back ? -by : by); if (c != *p || by == 0) at++; putchar(c); }
	putchar('\n'); return 0;
}
