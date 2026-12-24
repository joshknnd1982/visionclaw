# C and C++ on Windows

- Read a line with fgets in C and with std::getline in C++, then turn it into a number with strtol or std::stoi and check it. scanf leaves the end of the line behind.
- Random numbers: srand with time once at the start, then rand in C; std::mt19937 from the header random in C++.
- A window needs the libraries user32.lib, gdi32.lib and comctl32.lib named when it is built, and begins at WinMain.
- Every function is declared before it is used, and every warning of the compiler is worth correcting.
