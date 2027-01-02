import { useState, type CSSProperties, type KeyboardEvent, type PointerEvent } from 'react';
import { fromHsv, parseColor, toHsv, type HSV } from './color';

const COLORS = ['#e5484d', '#f76b15', '#ffc53d', '#46a758', '#12a594', '#3e63dd', '#8e4ec6', '#d6409f', '#8b8d98'];
const unit = (v: number) => Math.min(1, Math.max(0, v));

interface Props {
  /** what is typed. parseColor() tells if it is a color */
  value: string;
  onChange: (value: string) => void;
  disabled?: boolean;
  /** the choice that stands for no color of its own */
  none?: string;
}

/**
 * The family's tab color: ready-made ones, a picker and a field to paste into.
 * The picker is part of the page. TouchDesigner's browser renders off screen and does not
 * show the popup of a native color input.
 */
export function ColorField({ value, onChange, disabled, none }: Props) {
  const [open, setOpen] = useState(false);
  const [picked, setPicked] = useState<HSV>([220, 0.7, 0.85]);
  const hex = parseColor(value);
  // Greys have no hue and black has no saturation. Keep what was picked as long as it gives this color.
  const hsv = !hex || fromHsv(picked) === hex ? picked : toHsv(hex);
  const [hue, saturation, brightness] = hsv;
  const pick = (next: HSV) => { setPicked(next); onChange(fromHsv(next)); };

  const point = (e: PointerEvent<HTMLDivElement>) => {
    const box = e.currentTarget.getBoundingClientRect();
    pick([hue, unit((e.clientX - box.left) / box.width), 1 - unit((e.clientY - box.top) / box.height)]);
  };
  const onKeyDown = (e: KeyboardEvent) => {
    const by = e.shiftKey ? 0.1 : 0.01;
    const move = { ArrowLeft: [-by, 0], ArrowRight: [by, 0], ArrowUp: [0, by], ArrowDown: [0, -by] }[e.key];
    if (!move) return;
    e.preventDefault();
    pick([hue, unit(saturation + move[0]), unit(brightness + move[1])]);
  };

  return (
    <div className="color-field">
      <div className="swatches" role="group" aria-label="Choose a color">
        {none && <button type="button" aria-pressed={!value} disabled={disabled} className="swatch none" onClick={() => onChange('')}>{none}</button>}
        {COLORS.map(c => (
          <button key={c} type="button" aria-pressed={hex === c} aria-label={c} title={c} disabled={disabled}
            className="swatch" style={{ background: c }} onClick={() => onChange(c)} />
        ))}
        <button type="button" className="swatch custom" aria-expanded={open && !disabled} aria-pressed={!!hex && !COLORS.includes(hex)}
          aria-label="Pick any color" title="Pick any color" disabled={disabled} onClick={() => setOpen(!open)}>
          <span style={{ background: hex || 'var(--night)' }} />
        </button>
        <input type="text" className="field short mono" aria-label="Family color" disabled={disabled} value={value}
          aria-invalid={!!value.trim() && !hex} placeholder="#3e63dd" spellCheck={false}
          onChange={e => onChange(e.target.value)} onBlur={() => { if (hex && hex !== value) onChange(hex); }} />
      </div>
      {!!value.trim() && !hex && <div className="warning hint">Use a hex code like #3e63dd, or three values like 0.24 0.39 0.87.</div>}
      {open && !disabled && (
        <div className="picker" style={{ '--hue': `hsl(${hue} 100% 50%)` } as CSSProperties}>
          <div className="picker-area" role="slider" tabIndex={0} aria-label="Saturation and brightness"
            aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(saturation * 100)}
            aria-valuetext={`Saturation ${Math.round(saturation * 100)}%, brightness ${Math.round(brightness * 100)}%`}
            onPointerDown={e => { if (e.button !== 0) return; e.currentTarget.setPointerCapture(e.pointerId); point(e); }}
            onPointerMove={e => { if (e.currentTarget.hasPointerCapture(e.pointerId)) point(e); }} onKeyDown={onKeyDown}>
            <span style={{ left: `${saturation * 100}%`, top: `${(1 - brightness) * 100}%`, background: fromHsv(hsv) }} />
          </div>
          <input type="range" className="picker-hue" min={0} max={359} step={1} aria-label="Hue" value={Math.round(hue) % 360}
            onChange={e => pick([Number(e.target.value), saturation, brightness])} />
        </div>
      )}
    </div>
  );
}
