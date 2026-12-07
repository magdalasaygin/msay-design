// msay-design · canonical item strings and their hash (BLUEPRINT 5 step 6). Needs core.js.
// cw_figma.py builds the same strings from the model: change both together.
// Fields are joined with U+001F and modes with U+001E, so no field text can shift a boundary.
const US = '\x1f', RS = '\x1e';
const vis = x => x === false ? '0' : '1';
const bnd = (bv, refOf) => Object.keys(bv || {}).filter(f => bv[f] && bv[f].id).sort().map(f => f + '=' + refOf(bv[f].id)).join(',');
// Variable: name, type, scopes (sorted), WEB syntax, hidden, description, then Mode=value per mode in mode order.
const cvar = (v, col, refOf) => [v.name, v.resolvedType, v.scopes.slice().sort().join(','), (v.codeSyntax || {}).WEB || '', v.hiddenFromPublishing ? '1' : '0', unesc(v.description), col.modes.map(m => m.name + '=' + cval(v.valuesByMode[m.modeId], v.resolvedType, refOf)).join(RS)].join(US);
const ctext = (s, refOf) => [s.name, s.fontName.family, s.fontName.style, n4(s.fontSize), s.lineHeight.unit === 'AUTO' ? 'AUTO' : s.lineHeight.unit + ':' + n4(s.lineHeight.value), s.letterSpacing.unit + ':' + n4(s.letterSpacing.value), s.textCase || 'ORIGINAL', s.textDecoration || 'NONE', n4(s.paragraphSpacing || 0), n4(s.paragraphIndent || 0), s.leadingTrim || 'NONE', bnd(s.boundVariables, refOf), unesc(s.description)].join(US);
const ceff1 = (e, refOf) => (e.type === 'DROP_SHADOW' || e.type === 'INNER_SHADOW') ? [e.type, vis(e.visible), n4(e.offset.x), n4(e.offset.y), n4(e.radius), n4(e.spread || 0), hex8(e.color), e.boundVariables && e.boundVariables.color ? refOf(e.boundVariables.color.id) : '', e.blendMode || 'NORMAL'].join(',') : [e.type, vis(e.visible), n4(e.radius)].join(',');
const ceff = (s, refOf) => [s.name, unesc(s.description), s.effects.map(e => ceff1(e, refOf)).join(';')].join(US);
// Layout grids: STRETCH ignores sectionSize and CENTER ignores offset, so those fields are left out.
const cgrid1 = (g, refOf) => g.pattern === 'GRID' ? ['GRID', vis(g.visible), g.color ? hex8(g.color) : '', n4(g.sectionSize || 0), bnd(g.boundVariables, refOf)].join(',') : [g.pattern, vis(g.visible), g.color ? hex8(g.color) : '', g.alignment || '', n4(g.gutterSize || 0), n4(g.count || 0), g.alignment === 'CENTER' ? '' : n4(g.offset || 0), g.alignment === 'STRETCH' ? '' : n4(g.sectionSize || 0), bnd(g.boundVariables, refOf)].join(',');
const cgrid = (s, refOf) => [s.name, unesc(s.description), s.layoutGrids.map(g => cgrid1(g, refOf)).join(';')].join(US);
