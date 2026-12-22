#include <stdio.h>
#include <ctype.h>
/* Known source, for tests/live_goose.py: counts what is typed and says the longest word. */
__declspec(noinline) int vowel(int c) { c = tolower(c); return c == 'a' || c == 'e' || c == 'i' || c == 'o' || c == 'u'; }
int main(void) {
	int c, lines = 0, words = 0, vowels = 0, length = 0, longest = 0; char word[64], best[64] = "";
	while ((c = getchar()) != EOF) {
		if (c == '\n') lines++;
		if (vowel(c)) vowels++;
		if (isalpha(c)) { if (length < 63) word[length++] = (char)c; }
		else { if (length) { words++; if (length > longest) { longest = length; word[length] = 0; for (int i = 0; i <= length; i++) best[i] = word[i]; } } length = 0; }
	}
	if (length) { words++; if (length > longest) { longest = length; word[length] = 0; for (int i = 0; i <= length; i++) best[i] = word[i]; } }
	printf("Lines: %d\nWords: %d\nVowels: %d\nLongest: %s\n", lines, words, vowels, longest ? best : "none");
	return 0;
}
