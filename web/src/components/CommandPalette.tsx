// Ctrl/Cmd+K command palette: a searchable list of pages, apps, agents and a few actions, driven entirely from the keyboard.
import { Box, Dialog, InputBase, Typography, useColorScheme } from "@mui/material";
import { useEffect, useId, useMemo, useState } from "react";
import { useMatches, useNavigate } from "react-router";
import { NEXT_MODE } from "../app/theme";
import { useListAgentsQuery } from "../features/agents/agentsApi";
import { useListAppsQuery } from "../features/apps/appsApi";

type Command = { id: string; group: string; label: string; keywords?: string; run: () => void };

/** Global Ctrl/Cmd+K. Ignored once a dialog is open, while composing (IME) or when already handled. */
export function usePaletteShortcut(open: boolean, setOpen: (v: boolean) => void) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (!(e.metaKey || e.ctrlKey) || e.key.toLowerCase() !== "k" || e.defaultPrevented || e.isComposing) return;
      if (!open && document.querySelector('[role="dialog"]')) return;
      e.preventDefault();
      setOpen(!open);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, setOpen]);
}

function PaletteBody({ onClose }: { onClose: () => void }) {
  const navigate = useNavigate();
  const appId = useMatches().at(-1)?.params.appId;
  const apps = useListAppsQuery();
  const agents = useListAgentsQuery(appId ?? "", { skip: !appId });
  const { mode, setMode } = useColorScheme();
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const listId = useId();

  const go = (to: string) => () => void navigate(to);
  const commands = useMemo<Command[]>(() => [
    { id: "apps", group: "Go to", label: "Apps", run: go("/apps") },
    { id: "talk", group: "Go to", label: "Talk to an agent", keywords: "voice call microphone", run: go("/talk") },
    { id: "templates", group: "Go to", label: "Templates", run: go("/templates") },
    { id: "latency", group: "Go to", label: "Latency", keywords: "ttft speed", run: go("/latency") },
    { id: "prices", group: "Go to", label: "Prices", keywords: "cost inr", run: go("/prices") },
    ...(apps.data ?? []).map((a) => ({ id: `app-${a.id}`, group: "Go to", label: a.name, keywords: `app ${a.slug}`, run: go(`/apps/${a.id}`) })),
    ...(agents.data ?? []).map((g) => ({ id: `agent-${g.id}`, group: "Go to", label: g.name, keywords: `agent ${g.slug}`, run: go(`/apps/${g.app_id}/agents/${g.id}`) })),
    { id: "new-app", group: "Create", label: "New app", keywords: "create", run: go("/apps?new=1") },
    ...(appId ? [{ id: "new-agent", group: "Create", label: "New agent", keywords: "create", run: go(`/apps/${appId}/agents/new`) }] : []),
    { id: "theme", group: "Preferences", label: "Toggle theme", keywords: "dark light appearance", run: () => mode && setMode(NEXT_MODE[mode]) },
    // eslint-disable-next-line react-hooks/exhaustive-deps
  ], [apps.data, agents.data, appId, mode]);

  // shortcut: substring match only, upgrade to fuzzy ranking when there are more than ~50 items.
  const q = query.trim().toLowerCase();
  const results = commands.filter((c) => !q || `${c.label} ${c.keywords ?? ""}`.toLowerCase().includes(q));
  const at = Math.min(active, Math.max(results.length - 1, 0));
  // Combobox pattern: keyboard focus stays in the input, and aria-activedescendant points at the highlighted option.
  const optionId = (c: Command) => `${listId}-${c.id}`;
  const run = (c?: Command) => { if (c) { onClose(); c.run(); } };

  const onKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowDown") { e.preventDefault(); setActive((at + 1) % Math.max(results.length, 1)); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setActive((at - 1 + results.length) % Math.max(results.length, 1)); }
    else if (e.key === "Enter") { e.preventDefault(); run(results[at]); }
  };
  const groups = [...new Set(results.map((c) => c.group))];

  return (
    <>
      <InputBase autoFocus fullWidth placeholder="Search or jump to..." value={query}
        onChange={(e) => { setQuery(e.target.value); setActive(0); }} onKeyDown={onKeyDown}
        inputProps={{ role: "combobox", "aria-label": "Search commands", "aria-expanded": true, "aria-controls": listId, "aria-autocomplete": "list", "aria-activedescendant": results[at] ? optionId(results[at]) : undefined }}
        sx={{ px: 4, height: 52, fontSize: 15, borderBottom: "1px solid var(--vap-border)" }} />
      <Box id={listId} role="listbox" aria-label="Results" sx={{ maxHeight: 360, overflowY: "auto", p: 2 }}>
        {results.length === 0 && <Typography role="status" variant="body2" color="text.secondary" sx={{ p: 3 }}>No results for &quot;{query}&quot;</Typography>}
        {groups.map((g) => (
          <Box key={g} role="group" aria-label={g}>
            <Typography variant="caption" color="text.secondary" aria-hidden sx={{ display: "block", px: 2, py: 1 }}>{g}</Typography>
            {results.filter((c) => c.group === g).map((c) => (
              <Box key={c.id} id={optionId(c)} role="option" aria-selected={results[at] === c} onClick={() => run(c)} onMouseMove={() => setActive(results.indexOf(c))}
                sx={{ height: 32, display: "flex", alignItems: "center", px: 2, borderRadius: "6px", fontSize: 13, cursor: "pointer", bgcolor: results[at] === c ? "action.selected" : "transparent" }}>
                {c.label}
              </Box>
            ))}
          </Box>
        ))}
      </Box>
    </>
  );
}

/** Dialog wrapper for the palette. Running a command or pressing Escape closes it. */
export function CommandPalette({ open, onClose }: { open: boolean; onClose: () => void }) {
  return (
    <Dialog open={open} onClose={onClose}
      slotProps={{ paper: { "aria-label": "Command palette", sx: { position: "fixed", top: "15vh", m: 0, width: 560, maxWidth: "calc(100vw - 32px)", borderRadius: "12px" } } }}>
      <PaletteBody onClose={onClose} />
    </Dialog>
  );
}
