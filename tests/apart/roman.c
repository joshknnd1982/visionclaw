#include <stdio.h>
#include <stdlib.h>
/* Known source, for tests/live_goose.py, held out: a number in Roman letters. Written before anything was run on it. */
static const int values[] = {1000, 900, 500, 400, 100, 90, 50, 40, 10, 9, 5, 4, 1};
static const char *signs[] = {"M", "CM", "D", "CD", "C", "XC", "L", "XL", "X", "IX", "V", "IV", "I"};
__declspec(noinline) int roman(int number, char *into) {
	int length = 0;
	for (int i = 0; i < 13; i++)
		while (number >= values[i]) {
			for (const char *p = signs[i]; *p; p++) into[length++] = *p;
			number -= values[i];
		}
	into[length] = 0;
	return length;
}
int main(int argc, char **argv) {
	char text[64];
	int number, length;
	if (argc != 2) { puts("Give one number."); return 1; }
	number = atoi(argv[1]);
	if (number < 1 || number > 3999) { puts("From 1 to 3999 only."); return 2; }
	length = roman(number, text);
	printf("%d is %s, %d letters\n", number, text, length);
	return 0;
}
