using System; using System.Collections.Generic; using System.Linq;
class Note { public string Text; public int Stars; }
class Program {
	static string Shorten(string t, int most) { return t.Length <= most ? t : t.Substring(0, most - 3) + "..."; }
	static int Main(string[] a) { var notes = new List<Note>(); foreach (var x in a) notes.Add(new Note { Text = x.TrimEnd('*'), Stars = x.Count(c => c == '*') });
		foreach (var n in notes.OrderByDescending(n => n.Stars).ThenBy(n => n.Text)) Console.WriteLine("{0}: {1}", n.Stars, Shorten(n.Text, 12)); return notes.Count; } }
