#include <stdio.h>
#include <stdlib.h>
#include <string.h>
/* Known source: the measurement of 2026-12-22. */
struct item { char name[24]; int count; double price; };
__declspec(noinline) int checksum(const char *text) { int sum = 7; while (*text) sum = (sum * 31 + (unsigned char)*text++) % 65521; return sum; }
__declspec(noinline) int leap(int year) { return (year % 4 == 0 && year % 100 != 0) || year % 400 == 0; }
__declspec(noinline) int days(int month, int year) { static const int table[12] = {31,28,31,30,31,30,31,31,30,31,30,31}; if (month < 1 || month > 12) return -1; return table[month - 1] + (month == 2 && leap(year)); }
__declspec(noinline) double total(const struct item *items, int n) { double sum = 0; for (int i = 0; i < n; i++) { double line = items[i].count * items[i].price; if (items[i].count >= 10) line *= 0.9; sum += line; } return sum; }
__declspec(noinline) void squeeze(char *out, const char *in) { int n; while (*in) { for (n = 1; in[n] == in[0] && n < 9; n++); *out++ = *in; if (n > 1) *out++ = (char)('0' + n); in += n; } *out = 0; }
int main(int argc, char **argv) {
	if (argc < 3) { puts("Use: shapes checksum TEXT, days MONTH YEAR, squeeze TEXT, order COUNT PRICE"); return 2; }
	if (!strcmp(argv[1], "checksum")) printf("Checksum %d\n", checksum(argv[2]));
	else if (!strcmp(argv[1], "days") && argc > 3) printf("%d days\n", days(atoi(argv[2]), atoi(argv[3])));
	else if (!strcmp(argv[1], "squeeze")) { char out[512]; if (strlen(argv[2]) > 250) return 3; squeeze(out, argv[2]); puts(out); }
	else if (!strcmp(argv[1], "order") && argc > 3) { struct item two[2] = {{"apple", 0, 0}, {"pear", 3, 1.25}}; two[0].count = atoi(argv[2]); two[0].price = atof(argv[3]); printf("Total %.2f\n", total(two, 2)); }
	else { puts("Unknown word."); return 2; }
	return 0;
}
