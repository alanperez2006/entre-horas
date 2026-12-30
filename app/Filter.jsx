import { useEffect, useId, useRef, useState } from "react";
import { Check, ChevronDown } from "lucide-react";

export default function Filter({ icon: Icon, label, value, onChange, options, kind }) {
  const id = useId();
  const root = useRef(null);
  const list = useRef(null);
  const trigger = useRef(null);
  const search = useRef({ text: "", time: 0 });
  const [active, setActive] = useState(null);
  const [above, setAbove] = useState(false);
  const selected = options.findIndex(option => option.value === value);
  const open = active !== null;
  const current = options[selected];

  function show(index = selected) {
    trigger.current.focus({ preventScroll: true });
    const rect = trigger.current.getBoundingClientRect();
    const below = window.innerHeight - rect.bottom;
    setAbove(below < (kind === "lead" ? 225 : 315) && rect.top > below);
    setActive(Math.max(0, index));
  }

  function choose(index) {
    onChange(options[index].value);
    setActive(null);
    trigger.current.focus({ preventScroll: true });
  }

  useEffect(() => {
    if (!open) return;
    function dismiss(event) {
      if (!root.current.contains(event.target)) setActive(null);
    }
    document.addEventListener("pointerdown", dismiss);
    return () => document.removeEventListener("pointerdown", dismiss);
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const menu = list.current;
    const row = menu.children[active];
    if (!row) return;
    const top = row.offsetTop;
    const bottom = top + row.offsetHeight;
    if (top < menu.scrollTop) menu.scrollTop = top;
    else if (bottom > menu.scrollTop + menu.clientHeight) menu.scrollTop = bottom - menu.clientHeight;
  }, [open, active]);

  function handleKey(event) {
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    const { key } = event;
    if (key === "Tab") {
      setActive(null);
      return;
    }
    if (key === "Escape") {
      if (open) event.preventDefault();
      setActive(null);
      return;
    }
    if (key === "Enter" || key === " ") {
      event.preventDefault();
      if (open) choose(active);
      else show();
      return;
    }
    const last = options.length - 1;
    let index;
    if (key === "Home") index = 0;
    else if (key === "End") index = last;
    else if (key === "ArrowDown") index = open ? Math.min(last, active + 1) : selected;
    else if (key === "ArrowUp") index = open ? Math.max(0, active - 1) : selected;
    else if (key.length === 1) {
      const time = Date.now();
      const text = (time - search.current.time < 750 ? search.current.text : "") + key.toLowerCase();
      search.current = { text, time };
      index = options.findIndex(option => [option.label, option.title, option.detail]
        .some(part => part?.toLowerCase().startsWith(text)));
      if (index < 0) return;
    } else return;
    event.preventDefault();
    if (open) setActive(index);
    else show(index);
  }

  return (
    <div className={`picker picker-${kind}`} ref={root}>
      <button type="button" className="filter" role="combobox" ref={trigger}
        aria-label={label + ", " + current.label} aria-expanded={open}
        aria-controls={open ? id : undefined} aria-haspopup="listbox"
        aria-activedescendant={open ? id + "-" + active : undefined}
        onKeyDown={handleKey} onBlur={() => setActive(null)}
        onClick={() => open ? setActive(null) : show()}>
        <Icon aria-hidden="true" />
        <span>{current.label}</span>
        <ChevronDown aria-hidden="true" />
      </button>
      {open && (
        <div className={`pickerPanel${above ? " above" : ""}`}
          onMouseDown={event => event.preventDefault()}>
          <div className="pickerList" ref={list} role="listbox" id={id} aria-label={label}>
            {options.map((option, index) => (
              <div role="option" id={id + "-" + index} key={option.value}
                aria-selected={index === selected} data-active={active === index}
                className="pickerOption" onClick={() => choose(index)}>
                {option.badge && <span className="pickerBadge">{option.badge}</span>}
                <span className="pickerCopy">
                  <span>{option.title ?? option.label}</span>
                  {option.detail && <small>{option.detail}</small>}
                </span>
                {index === selected && <Check aria-hidden="true" size={18} strokeWidth={2.6}/>}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
