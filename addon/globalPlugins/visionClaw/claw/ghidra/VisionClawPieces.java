// VisionClaw: writes every function of a program as decompiled C and as assembly, one file each, for a local model to read.
// Copyright (C) 2026 Josh Kennedy. GNU General Public License, version 2 or later.
import ghidra.app.decompiler.*;
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.data.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;

public class VisionClawPieces extends GhidraScript {
	static String j(String s) {
		StringBuilder b = new StringBuilder("\"");
		for (char c : s.toCharArray()) {
			if (c == '"' || c == '\\') b.append('\\').append(c);
			else if (c < 32 || c > 126) b.append(String.format("\\u%04x", (int) c));
			else b.append(c);
		}
		return b.append('"').toString();
	}

	static String list(Collection<String> names) {
		StringBuilder b = new StringBuilder("[");
		for (String n : names) b.append(b.length() > 1 ? "," : "").append(j(n));
		return b.append("]").toString();
	}

	static String map(Map<String, String> found) {
		StringBuilder b = new StringBuilder("{");
		for (Map.Entry<String, String> e : found.entrySet()) b.append(b.length() > 1 ? "," : "").append(j(e.getKey())).append(":").append(j(e.getValue()));
		return b.append("}").toString();
	}

	static String lists(Map<String, List<String>> found) {
		StringBuilder b = new StringBuilder("{");
		for (Map.Entry<String, List<String>> e : found.entrySet()) b.append(b.length() > 1 ? "," : "").append(j(e.getKey())).append(":").append(list(e.getValue()));
		return b.append("}").toString();
	}

	// What a table or a constant holds: at most 128 bytes of memory that the program's file fills and that is no code.
	String bytesAt(Address at) {
		ghidra.program.model.mem.MemoryBlock block = currentProgram.getMemory().getBlock(at);
		if (block == null || !block.isInitialized() || block.isExecute()) return "";
		int room = (int) Math.min(128, block.getEnd().subtract(at) + 1);
		byte[] held = new byte[room];
		try {
			currentProgram.getMemory().getBytes(at, held);
		} catch (Exception e) {
			return "";
		}
		StringBuilder b = new StringBuilder();
		for (byte one : held) b.append(String.format("%02x", one & 255));
		return b.toString();
	}

	// A function Ghidra knows by its fingerprint as one of a compiler's library.
	boolean library(Function f) {
		for (Bookmark mark : currentProgram.getBookmarkManager().getBookmarks(f.getEntryPoint()))
			if (mark.getCategory() != null && mark.getCategory().contains("Function ID")) return true;
		return false;
	}

	String decompiled(DecompInterface decompiler, Function f) {
		DecompileResults got = decompiler.decompileFunction(f, 30, monitor);
		return got != null && got.getDecompiledFunction() != null ? got.getDecompiledFunction().getC() : "";
	}

	// The texts a table of addresses leads to, from at on, up to the first place that leads to none; empty where at holds no such address.
	private List<String> led(Address at) {
		List<String> found = new ArrayList<>();
		int size = currentProgram.getDefaultPointerSize();
		try {
			for (int number = 0; number < 64; number++) {
				long to = size == 8 ? getLong(at.add(8L * number)) : getInt(at.add(4L * number)) & 0xffffffffL;
				Address place = at.getAddressSpace().getAddress(to);
				if (to < 4096 || currentProgram.getMemory().getBlock(place) == null || !currentProgram.getMemory().getBlock(place).isInitialized()) break;
				StringBuilder text = new StringBuilder();
				int letter = getByte(place) & 255;
				while (text.length() < 200 && (letter >= 32 && letter < 127 || letter == '\n' || letter == '\t' || letter == '\r')) {
					text.append((char) letter);
					letter = getByte(place.add(text.length())) & 255;
				}
				if (letter != 0) break;
				found.add(text.toString());
			}
		} catch (Exception e) {
			// What cannot be read ends the table.
		}
		return found;
	}

	@Override
	public void run() throws Exception {
		File out = new File(getScriptArgs()[0]);
		int most = Integer.parseInt(getScriptArgs()[1]);
		DecompInterface decompiler = new DecompInterface();
		decompiler.openProgram(currentProgram);
		try (Writer facts = new OutputStreamWriter(new FileOutputStream(new File(out, "facts.jsonl")), StandardCharsets.UTF_8)) {
			facts.write("{\"kind\":\"program\",\"language\":" + j(currentProgram.getLanguageID().toString()) + ",\"compiler\":" + j(String.valueOf(currentProgram.getCompiler()))
				+ ",\"format\":" + j(String.valueOf(currentProgram.getExecutableFormat())) + "}\n");
			// A result that is only ever compared with 0 is called bool, and then every other number is written as true: 1, 2 and 3 look
			// the same. Read as whole numbers, they are what they are, in the function and where it is used.
			Map<Function, String> read = new HashMap<>();
			Set<Function> again = new HashSet<>();
			int early = 0;
			for (Function f : currentProgram.getFunctionManager().getFunctions(true)) {
				if (monitor.isCancelled()) return;
				if (f.isExternal() || f.isThunk() || library(f)) continue;
				if (early++ >= most) break;
				String c = decompiled(decompiler, f);
				read.put(f, c);
				if (c.trim().startsWith("bool ")) {
					try {
						f.setReturnType(IntegerDataType.dataType, SourceType.USER_DEFINED);
						again.add(f);
						again.addAll(f.getCallingFunctions(monitor));
					} catch (Exception e) {
						// It stays as it was read.
					}
				}
			}
			for (Function f : again) if (read.containsKey(f)) read.put(f, decompiled(decompiler, f));
			for (Function f : currentProgram.getFunctionManager().getFunctions(true)) {
				if (monitor.isCancelled()) return;
				if (f.isExternal() || f.isThunk()) continue;
				boolean library = library(f);
				TreeMap<String, String> data = new TreeMap<>(), strings = new TreeMap<>();
				TreeMap<String, List<String>> led = new TreeMap<>();
				TreeSet<String> calls = new TreeSet<>(), callers = new TreeSet<>(), texts = new TreeSet<>(), fixed = new TreeSet<>();
				for (Function g : f.getCalledFunctions(monitor)) calls.add(g.getName());
				for (Function g : f.getCallingFunctions(monitor)) callers.add(g.getName());
				StringBuilder asm = new StringBuilder();
				int size = 0;
				for (Instruction i : currentProgram.getListing().getInstructions(f.getBody(), true)) {
					size++;
					if (size <= most) asm.append(i.getAddress()).append("  ").append(i.toString()).append('\n');
					for (Reference r : i.getReferencesFrom()) {
						Data d = getDataAt(r.getToAddress());
						if (d != null && d.hasStringValue() && d.getValue() != null) {
							texts.add(String.valueOf(d.getValue()));
							strings.put(r.getToAddress().toString(), String.valueOf(d.getValue()));
						}
						else if (r.getReferenceType().isData() || r.getReferenceType().isRead()) {
							String bytes = bytesAt(r.getToAddress());
							List<String> to = led(r.getToAddress());
							if (!to.isEmpty()) led.put(r.getToAddress().toString(), to);
							if (!bytes.isEmpty()) {
								data.put(r.getToAddress().toString(), bytes);
								// What stands where the program cannot write is the same for as long as it runs.
								if (!currentProgram.getMemory().getBlock(r.getToAddress()).isWrite()) fixed.add(r.getToAddress().toString());
							}
						}
					}
				}
				String c = read.getOrDefault(f, "");
				facts.write("{\"kind\":\"function\",\"name\":" + j(f.getName()) + ",\"at\":" + j(f.getEntryPoint().toString()) + ",\"library\":" + library + ",\"instructions\":" + size
					+ ",\"calls\":" + list(calls) + ",\"callers\":" + list(callers) + ",\"texts\":" + list(texts) + ",\"strings\":" + map(strings) + ",\"led\":" + lists(led) + ",\"fixed\":" + list(fixed) + ",\"data\":" + map(data) + ",\"c\":" + j(c) + ",\"asm\":" + j(library ? "" : asm.toString()) + "}\n");
			}
			facts.write("{\"kind\":\"end\"}\n");
		}
	}
}
