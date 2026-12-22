#include <stdio.h>
#include <stdlib.h>
#include <string.h>
/* Known source, for tests/live_goose.py: a calculator that takes the numbers first and the sign after them. */
static double stack[16]; static int top;
__declspec(noinline) int push(double v) { if (top == 16) return 0; stack[top++] = v; return 1; }
__declspec(noinline) int apply(char sign) { double a, b; if (top < 2) return 1; b = stack[--top]; a = stack[--top];
	switch (sign) { case '+': return !push(a + b); case '-': return !push(a - b); case 'x': return !push(a * b); case '/': if (b == 0) return 2; return !push(a / b); } return 3; }
int main(int argc, char **argv) {
	for (int i = 1; i < argc; i++) {
		if (strlen(argv[i]) == 1 && strchr("+-x/", argv[i][0])) { int wrong = apply(argv[i][0]); if (wrong == 1) { puts("Too few numbers."); return 1; } if (wrong == 2) { puts("Cannot divide by zero."); return 2; } }
		else { char *end; double v = strtod(argv[i], &end); if (*end) { printf("What is %s?\n", argv[i]); return 3; } if (!push(v)) { puts("Too many numbers."); return 1; } }
	}
	if (top != 1) { printf("%d numbers are left.\n", top); return 1; }
	printf("%.4f\n", stack[0]); return 0;
}
