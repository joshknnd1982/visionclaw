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

	@Override
	public void run() throws Exception {
		File out = new File(getScriptArgs()[0]);
		int most = Integer.parseInt(getScriptArgs()[1]);
		DecompInterface decompiler = new DecompInterface();
		decompiler.openProgram(currentProgram);
		try (Writer facts = new OutputStreamWriter(new FileOutputStream(new File(out, "facts.jsonl")), StandardCharsets.UTF_8)) {
			facts.write("{\"kind\":\"program\",\"language\":" + j(currentProgram.getLanguageID().toString()) + ",\"compiler\":" + j(String.valueOf(currentProgram.getCompiler()))
				+ ",\"format\":" + j(String.valueOf(currentProgram.getExecutableFormat())) + "}\n");
			int count = 0;
			for (Function f : currentProgram.getFunctionManager().getFunctions(true)) {
				if (monitor.isCancelled()) return;
				if (f.isExternal() || f.isThunk()) continue;
				boolean library = false;
				for (Bookmark mark : currentProgram.getBookmarkManager().getBookmarks(f.getEntryPoint()))
					if (mark.getCategory() != null && mark.getCategory().contains("Function ID")) library = true;
				TreeMap<String, String> data = new TreeMap<>();
				TreeSet<String> calls = new TreeSet<>(), callers = new TreeSet<>(), texts = new TreeSet<>();
				for (Function g : f.getCalledFunctions(monitor)) calls.add(g.getName());
				for (Function g : f.getCallingFunctions(monitor)) callers.add(g.getName());
				StringBuilder asm = new StringBuilder();
				int size = 0;
				for (Instruction i : currentProgram.getListing().getInstructions(f.getBody(), true)) {
					size++;
					if (size <= most) asm.append(i.getAddress()).append("  ").append(i.toString()).append('\n');
					for (Reference r : i.getReferencesFrom()) {
						Data d = getDataAt(r.getToAddress());
						if (d != null && d.hasStringValue() && d.getValue() != null) texts.add(String.valueOf(d.getValue()));
						else if (r.getReferenceType().isData() || r.getReferenceType().isRead()) {
							String bytes = bytesAt(r.getToAddress());
							if (!bytes.isEmpty()) data.put(r.getToAddress().toString(), bytes);
						}
					}
				}
				String c = "";
				if (!library && count < most) {
					DecompileResults got = decompiler.decompileFunction(f, 30, monitor);
					if (got != null && got.getDecompiledFunction() != null) c = got.getDecompiledFunction().getC();
				}
				count++;
				facts.write("{\"kind\":\"function\",\"name\":" + j(f.getName()) + ",\"at\":" + j(f.getEntryPoint().toString()) + ",\"library\":" + library + ",\"instructions\":" + size
					+ ",\"calls\":" + list(calls) + ",\"callers\":" + list(callers) + ",\"texts\":" + list(texts) + ",\"data\":" + map(data) + ",\"c\":" + j(c) + ",\"asm\":" + j(library ? "" : asm.toString()) + "}\n");
			}
			facts.write("{\"kind\":\"end\"}\n");
		}
	}
}
