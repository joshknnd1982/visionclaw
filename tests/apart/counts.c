#include <stdio.h>
/* Known source, for tests/live_goose.py, held out: what is typed is counted. Written before anything was run on it. */
__declspec(noinline) int kind(int c) {
	if (c >= '0' && c <= '9') return 1;
	if ((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z')) return 2;
	return c == ' ' || c == '\t' || c == '\n' ? 3 : 0;
}
__declspec(noinline) int most(const int *seen) {
	int best = 0;
	for (int i = 1; i < 26; i++) if (seen[i] > seen[best]) best = i;
	return best;
}
int main(void) {
	int seen[26] = {0}, count[4] = {0}, c, at;
	while ((c = getchar()) != EOF) {
		int k = kind(c);
		count[k]++;
		if (k == 2) seen[(c | 32) - 'a']++;
	}
	printf("Letters %d, digits %d, spaces %d, others %d\n", count[2], count[1], count[3], count[0]);
	if (count[2] == 0) { puts("No letters."); return 1; }
	at = most(seen);
	printf("Most often: %c, %d times\n", 'a' + at, seen[at]);
	return 0;
}
