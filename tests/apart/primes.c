#include <stdio.h>
#include <stdlib.h>
/* Known source, for tests/live_goose.py: the prime numbers up to a number, and their sum. */
__declspec(noinline) int prime(int n) { if (n < 2) return 0; for (int i = 2; i * i <= n; i++) if (n % i == 0) return 0; return 1; }
int main(int argc, char **argv) {
	int most, sum = 0, count = 0;
	if (argc != 2 || (most = atoi(argv[1])) < 1) { puts("Give one number above 0."); return 1; }
	for (int n = 2; n <= most; n++) if (prime(n)) { printf(count % 10 == 9 ? "%d\n" : "%d ", n); sum += n; count++; }
	printf("\n%d primes, sum %d\n", count, sum);
	return 0;
}
