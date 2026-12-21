'use strict';

var savedTheme = 'dark';
try { savedTheme = localStorage.getItem('apero-onboarding-theme') || 'dark'; }
catch (error) { savedTheme = 'dark'; }
document.documentElement.setAttribute('data-theme', savedTheme);

const form = document.getElementById('workspace-form');
const scanForm = document.getElementById('scan-form');
const scanSection = document.querySelector('.scan');
const scanButton = scanForm.querySelector('button');
const stageList = document.getElementById('stages');
const futureStages = document.getElementById('future-stages').content;
const stageItems = new Map(Array.from(
  [...stageList.children, ...futureStages.children], item =>
  [item.dataset.stage, item]));
const message = document.getElementById('message');
const words = document.getElementById('translations').dataset;
const navbar = document.querySelector('.navbar');
new ResizeObserver(() => document.documentElement.style.setProperty(
  '--onboarding-navbar-height', `${navbar.getBoundingClientRect().height}px`))
  .observe(navbar);
const token = document.querySelector('meta[name="csrf-token"]').content;
// the shared interactive figure viewer posts with GUI.post: every POST to
//   this server needs the page token (without it matplotlib's messages are
//   refused and the figure never draws)
const sharedPost = GUI.post;
GUI.post = (url, data, timeout) => sharedPost(url, {...(data || {}),
  csrf: token}, timeout);
const corePost = GUI.post;
GUI.post = (url, data, timeout) => corePost(url, {...data, csrf: token}, timeout);
let opened = null;
let generation = 0;
let pending = false;
let currentStage = null;
let rawReviewRevision = null;
let rawReviewComplete = false;
let headerIndexCards = [];
let selectedHeaderNames = [];
let selectedHeaderModes = {};
let availableDprtypes = [];

let fieldTip = null;

function moveFieldTip(event, anchor) {
  if (!fieldTip || fieldTip.hidden) return;
  const pointer = Number.isFinite(event.clientX) && Number.isFinite(event.clientY);
  const box = anchor ? anchor.getBoundingClientRect() : null;
  let x = pointer ? event.clientX + 14 : box.left;
  let y = pointer ? event.clientY + 16 : box.bottom + 8;
  if (x + fieldTip.offsetWidth > window.innerWidth - 8) {
    x = window.innerWidth - fieldTip.offsetWidth - 8;
  }
  if (y + fieldTip.offsetHeight > window.innerHeight - 8) {
    y = (pointer ? event.clientY : box.top) - fieldTip.offsetHeight - 12;
  }
  fieldTip.style.left = `${Math.max(4, x)}px`;
  fieldTip.style.top = `${Math.max(4, y)}px`;
}

function showFieldTip(element, event) {
  if (!fieldTip) {
    fieldTip = document.createElement('div');
    fieldTip.className = 'param-tip';
    fieldTip.setAttribute('role', 'tooltip');
    document.body.append(fieldTip);
  }
  const text = element.dataset.help || '';
  // the full description is one click away (on the name): say so when the
  //    tip shows less than all of it
  const more = element.dataset.helpMore === '1' || text.length > 420;
  fieldTip.innerHTML = `<span class="pt-key">${GUI.esc(
    element.dataset.helpKey)}</span>` +
    (element.dataset.helpHtml || GUI.esc(text.slice(0, 420))) +
    (element.dataset.helpMeta ? `<span class="pt-meta">${GUI.esc(
      element.dataset.helpMeta)}</span>` : '') +
    (more ? `<span class="pt-meta">${GUI.esc(words.fullDescription)}</span>`
      : '');
  fieldTip.hidden = false;
  moveFieldTip(event, element);
}

function hideFieldTip() {
  if (fieldTip) fieldTip.hidden = true;
}

document.addEventListener('mouseover', event => {
  const field = event.target.closest ? event.target.closest('[data-help]') : null;
  if (field) showFieldTip(field, event);
  else hideFieldTip();
});
document.addEventListener('mousemove', moveFieldTip);
document.addEventListener('focusin', event => {
  const field = event.target.closest ? event.target.closest('[data-help]') : null;
  if (field) showFieldTip(field, event);
});
document.addEventListener('focusout', hideFieldTip);

const topTabs = document.querySelectorAll('[data-top-tab]');
const topTabStages = {
  workspace: ['workspace'], raw: ['raw'], scaffold: ['scaffold'],
  configuration: ['configuration'], calibration: [
    'detector_static', 'preprocess', 'ref_pre_wave', 'night_pre_wave',
    'extract_lamps'], wavelength: ['static_wave', 'ref_post_wave',
    'night_post_wave'], review: ['review'], publish: ['publish']
};

function showTopPanel(name) {
  const docs = name === 'docs';
  const workspace = name === 'workspace';
  document.getElementById('workspace-panel').hidden = docs || !workspace;
  document.getElementById('stage-panel').hidden = docs || workspace;
  document.getElementById('docs-panel').hidden = !docs;
  document.getElementById('stage-activity').hidden = docs || !currentStage;
}

topTabs.forEach(button => button.addEventListener('click', () => {
  if (button.disabled) return;
  topTabs.forEach(item => item.classList.remove('active'));
  button.classList.add('active');
  if (button.dataset.topTab === 'docs') {
    document.getElementById('config-item-doc').hidden = true;
    showTopPanel('docs');
    loadDocs();
    return;
  }
  showTopPanel('workspace');
  const candidates = topTabStages[button.dataset.topTab] || [];
  const available = [...stageList.querySelectorAll('li')];
  const target = candidates.map(stage => available.find(item =>
    item.dataset.stage === stage)).find(Boolean);
  if (target) {
    target.scrollIntoView({block: 'nearest'});
    target.click();
  }
}));

const themeButton = document.getElementById('theme-toggle');
if (themeButton) {
  themeButton.addEventListener('click', () => {
    const theme = document.documentElement.dataset.theme === 'dark'
      ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', theme);
    try { localStorage.setItem('apero-onboarding-theme', theme); }
    catch (error) { /* The app remains usable without localStorage. */ }
  });
}
const stageActions = document.getElementById('stage-actions');
const stageActionsTitle = document.getElementById('stage-actions-title');
const stageMessage = document.getElementById('stage-message');
const stageLog = document.getElementById('stage-log');
const stageConsole = document.getElementById('stage-console');
const stagePlots = document.getElementById('stage-plots');
const runStageButton = document.getElementById('run-stage');
let logTimer = null;
// open states of the stage step tree (kept between polls)
const stepTreeOpen = {};
// the latest stage-log response (re-rendered when a step is toggled)
let lastStageLog = null;
// steps and saved checkpoints of the open stage, and whether it runs
let stageSteps = {steps: [], checkpoints: []};
let stageRunning = false;
let setupOpenedByUser = false;
const executionStages = new Set(['detector_static', 'preprocess',
  'ref_pre_wave', 'night_pre_wave', 'extract_lamps', 'static_wave',
  'ref_post_wave', 'night_post_wave']);
// apero_static stages: settings form, checkpoints and step actions
const staticStages = new Set(['detector_static', 'static_wave']);
// processing stages run as recipe steps with tunable constants
const parameterStages = new Set(['preprocess', 'ref_pre_wave',
  'night_pre_wave', 'ref_post_wave', 'night_post_wave']);
let processingSteps = [];
// preprocessing: its raw files and their state
let fileSteps = [];
// when the user last scrolled a scroll box that follows the running row
const userScrolled = {};

function followRow(box, row) {
  // keep the running row of a scroll box in view (the box scrolls, not the
  //   page), unless the user scrolled the box in the last few seconds
  if (Date.now() - (userScrolled[box.id] || 0) < 5000) return;
  const top = row.getBoundingClientRect().top -
    box.getBoundingClientRect().top + box.scrollTop;
  if (top >= box.scrollTop &&
      top + row.offsetHeight <= box.scrollTop + box.clientHeight) return;
  const target = Math.max(0, top - box.clientHeight / 2);
  if (Math.abs(box.scrollTop - target) < 1) return;
  box.dataset.autoScroll = '1';
  box.scrollTop = target;
}

const stagePurpose = {
  raw: document.querySelector('.raw-explainer > p').textContent,
  scaffold: words.setupPurpose, configuration: words.setupPurpose,
  detector_static: words.calibrationPurpose,
  preprocess: words.calibrationPurpose,
  ref_pre_wave: words.processingPurpose,
  night_pre_wave: words.processingPurpose,
  extract_lamps: words.processingPurpose,
  static_wave: words.wavePurpose,
  ref_post_wave: words.processingPurpose,
  night_post_wave: words.processingPurpose,
  review: words.reviewPurpose, publish: words.reviewPurpose
};
let visibleSteps = [];
let configurationData = null;
let configurationSetupPending = false;
let detectorSetupPending = false;
let configurationGroup = 'constants';
let showReviewedDefinitions = false;
let showRemovedDefinitions = false;
let draftTimer = null;
let draftSavePromise = null;
let suppressDraftSave = false;

function configurationGroups(result) {
  const review = result.review || {};
  return [
    ['constants', words.configConstants, review.constants || []],
    ['keywords', words.configKeywords, review.keywords || []],
    ['files', words.configFiles, review.files || []],
    ['recipes', words.configRecipes, review.recipes || []],
    ['sequences', words.configSequences, review.sequences || []]
  ];
}

function configurationEditorValue(field) {
  if (!field) return undefined;
  if (field.readValue) return field.readValue();
  const dtype = field.dataset.dtype || '';
  if (dtype === 'bool') return field.value === 'null' ? null : field.value === 'true';
  if (dtype === 'int') {
    if (field.value.trim() === '') return null;
    return Number(field.value);
  }
  if (dtype === 'float') {
    if (field.value.trim() === '') return null;
    return Number(field.value);
  }
  if (['list', 'dict', 'option'].includes(dtype)) {
    try { return JSON.parse(field.value); }
    catch (error) { return field.value; }
  }
  return field.value;
}

function configurationItems() {
  const groups = {};
  document.querySelectorAll('#configuration-groups details').forEach(section => {
    groups[section.dataset.group] = [...section.querySelectorAll(
      '.configuration-item')].map(row => {
        const hkeys = row.querySelector('.configuration-hkeys')?.readValue()
          || [];
        const output = {
          ...(row.definitionEdits || {}),
          name: row.dataset.name,
          included: isDefinitionIncluded(row.querySelector('[data-include]')),
          confirmed: row.querySelector('input[data-confirm]').checked,
          line: Number(row.dataset.line || 0),
          field: row.dataset.field || undefined,
          value: configurationEditorValue(row.querySelector('[data-value]')),
          sequence: row.dataset.sequence || undefined
        };
        const shortname = row.querySelector('[data-shortname-edit]');
        if (shortname) output.shortname = shortname.value;
        const description = row.querySelector('[data-description-edit]');
        if (description) output.description = description.value;
        const recipes = row.querySelectorAll('[data-sequence-recipe]:checked');
        if (recipes.length) {
          output.recipes = [...recipes].map(input => input.value);
        }
        if (section.dataset.group === 'files') output.hkeys = hkeys;
        const disabled = row.querySelector('[data-disabled]');
        if (disabled) output.disabled = disabled.dataset.state === 'disabled';
        return output;
      });
  });
  return groups;
}

function isDefinitionIncluded(control) {
  return control?.dataset.state !== 'removed';
}

function setDefinitionDisposition(control, included) {
  control.dataset.state = included ? 'keep' : 'removed';
  control.textContent = included ? words.keepDefinition : words.removeDefinition;
  control.classList.toggle('is-removed', !included);
}

function validateConfigurationField(field) {
  const value = configurationEditorValue(field);
  let valid = !['int', 'float'].includes(field.dataset.dtype) ||
    value === null || Number.isFinite(value);
  if (field.dataset.dtype === 'int' && value !== null) valid = Number.isInteger(value);
  if (['list', 'dict'].includes(field.dataset.dtype)) {
    valid = value !== field.value;
    valid = valid && Array.isArray(value) === (field.dataset.dtype === 'list');
    valid = valid && (typeof value === 'object' && !Array.isArray(value)) ===
      (field.dataset.dtype === 'dict');
  }
  const minimum = Number(field.dataset.minimum);
  const maximum = Number(field.dataset.maximum);
  if (field.dataset.minimum !== '' && typeof value === 'number' &&
      value < minimum) valid = false;
  if (field.dataset.maximum !== '' && typeof value === 'number' &&
      value > maximum) valid = false;
  field.setAttribute('aria-invalid', valid ? 'false' : 'true');
  field.closest('.configuration-item')?.classList.toggle('invalid', !valid);
  return valid;
}

function updateConfigurationApproval() {
  const checks = [...document.querySelectorAll(
    '#configuration-groups input[data-confirm]')];
  const fields = [...document.querySelectorAll(
    '#configuration-groups .configuration-item [data-value]')].filter(field =>
      isDefinitionIncluded(field.closest('.configuration-item')
        .querySelector('[data-include]')));
  const valid = fields.every(validateConfigurationField);
  document.getElementById('approve-configuration').disabled =
    !checks.length || !checks.every(check => check.checked ||
      !isDefinitionIncluded(check.closest('.configuration-item')
        .querySelector('[data-include]'))) || !valid;
  filterConfigurationRows();
}

function filterConfigurationRows() {
  const excluded = new Set([...document.querySelectorAll(
    '#configuration-groups [data-shortname]')].filter(row =>
      !isDefinitionIncluded(row.querySelector('[data-include]')) ||
      row.querySelector('[data-disabled]')?.dataset.state === 'disabled')
    .map(row => row.dataset.shortname));
  document.querySelectorAll('#configuration-groups details').forEach(section => {
    section.hidden = section.dataset.group !== configurationGroup;
    section.querySelectorAll('.configuration-item').forEach(row => {
      const included = isDefinitionIncluded(row.querySelector('[data-include]'));
      const reviewed = row.querySelector('[data-confirm]').checked;
      row.classList.toggle('removed', !included);
      row.classList.toggle('reviewed', reviewed && included);
      row.hidden = (!included && !showRemovedDefinitions) ||
        (included && reviewed && !showReviewedDefinitions);
      const membership = row.querySelector('.configuration-recipes');
      if (membership && row.dataset.recipeList) {
        const selected = [...row.querySelectorAll(
          '[data-sequence-recipe]:checked')].map(input => input.value);
        const names = selected.length ? selected :
          JSON.parse(row.dataset.recipeList);
        membership.textContent = names.filter(name => !excluded.has(name))
          .join(', ');
      }
    });
  });
}

function configurationCollectionEditor(item, selected) {
  const holder = document.createElement('div');
  holder.className = 'configuration-collection';
  const rows = document.createElement('div');
  const isDict = item.dtype === 'dict';
  const readEntry = input => {
    if (item.dtypei === 'int' || item.dtypei === 'float') return Number(input.value);
    if (item.dtypei === 'bool') return input.value === 'true';
    if (item.dtypei === 'list' || item.dtypei === 'dict') {
      try { return JSON.parse(input.value); } catch (error) { return input.value; }
    }
    return input.value;
  };
  holder.readValue = () => {
    const entries = [...rows.children].map(row => [
      row.querySelector('[data-entry-key]')?.value,
      readEntry(row.querySelector('[data-entry-value]'))]);
    return isDict ? Object.fromEntries(entries) : entries.map(entry => entry[1]);
  };
  const changed = () => {
    updateConfigurationApproval(); scheduleDraftSave();
  };
  const addEntry = (key, value) => {
    const row = document.createElement('div'); row.className = 'collection-entry';
    if (isDict) {
      const keyInput = document.createElement('input');
      keyInput.dataset.entryKey = '1'; keyInput.value = key;
      keyInput.addEventListener('input', changed); row.append(keyInput);
    }
    const input = document.createElement(item.dtypei === 'bool' ? 'select' : 'input');
    input.dataset.entryValue = '1';
    if (item.dtypei === 'bool') {
      [true, false].forEach(value => {
        const option = document.createElement('option');
        option.value = String(value); option.textContent = String(value);
        input.append(option);
      });
    } else if (['int', 'float'].includes(item.dtypei)) {
      input.type = 'number'; input.step = item.dtypei === 'int' ? '1' : 'any';
    }
    input.value = typeof value === 'object' ? JSON.stringify(value) : value ?? '';
    input.addEventListener('input', changed);
    const remove = document.createElement('button'); remove.type = 'button';
    remove.textContent = '\u00d7'; remove.title = words.remove;
    remove.addEventListener('click', () => { row.remove(); changed(); });
    row.append(input, remove); rows.append(row);
  };
  const entries = isDict ? Object.entries(selected || {}) :
    (Array.isArray(selected) ? selected : []).map(value => ['', value]);
  entries.forEach(entry => addEntry(...entry));
  const add = document.createElement('button'); add.type = 'button';
  add.textContent = '+'; add.title = words.add;
  add.addEventListener('click', () => { addEntry('', ''); changed(); });
  holder.append(rows, add);
  return holder;
}

// the type, limits and options of a definition (one line under its tip)
function configurationMeta(item) {
  const details = [];
  if (item.dtype) details.push(`Type: ${item.dtype}`);
  if (item.dtypei) details.push(`Elements: ${item.dtypei}`);
  if (item.minimum !== null && item.minimum !== undefined) {
    details.push(`Minimum: ${item.minimum}`);
  }
  if (item.maximum !== null && item.maximum !== undefined) {
    details.push(`Maximum: ${item.maximum}`);
  }
  if (item.options?.length) details.push(`Options: ${item.options.join(', ')}`);
  return details.join('  |  ');
}

// hover help of a definition name: the (rendered) long description, its
//    type and limits, and a pointer to the full text
function setDefinitionHelp(element, item, group) {
  element.dataset.helpKey = item.display_name || item.name;
  element.dataset.help = configurationTip(item, group);
  if (item.tooltip_html) element.dataset.helpHtml = item.tooltip_html;
  element.dataset.helpMeta = configurationMeta(item);
  const long = item.long_description || '';
  element.dataset.helpMore = long.length > 420 ||
    (long && long !== item.description) ? '1' : '0';
}

function configurationTip(item, group) {
  const details = [item.description || item.short_description ||
    (['recipes', 'sequences', 'files'].includes(group)
      ? words.noDescription : '')];
  if (item.dtype) details.push(`Type: ${item.dtype}`);
  if (item.dtypei) details.push(`Elements: ${item.dtypei}`);
  if (item.minimum !== null && item.minimum !== undefined) {
    details.push(`Minimum: ${item.minimum}`);
  }
  if (item.maximum !== null && item.maximum !== undefined) {
    details.push(`Maximum: ${item.maximum}`);
  }
  if (item.options?.length) details.push(`Options: ${item.options.join(', ')}`);
  if (group === 'sequences' && item.recipes?.length) {
    details.push(`Recipes: ${item.recipes.join(', ')}`);
  }
  if (item.long_description && item.long_description !== item.description &&
      !item.long_description.startsWith('!!!')) {
    details.push(item.long_description);
  }
  return details.filter(Boolean).join('\n\n');
}

function showConfigurationDoc(item) {
  const panel = document.getElementById('config-item-doc');
  document.getElementById('config-item-doc-title').textContent = item.name;
  const body = document.getElementById('config-item-doc-body');
  body.innerHTML = item.documentation_html || GUI.esc(
    item.long_description || item.description || '');
  if (item.recipes?.length) {
    const recipes = document.createElement('p');
    recipes.textContent = item.recipes.join(', '); body.append(recipes);
  }
  panel.hidden = false;
  showTopPanel('docs');
}

function configurationValueEditor(item, previous) {
  const dtype = item.dtype || 'str';
  const selected = previous.value ?? item.value;
  let field;
  if (item.options?.length) {
    field = document.createElement('select');
    item.options.forEach(option => {
      const choice = document.createElement('option');
      choice.value = JSON.stringify(option);
      choice.textContent = String(option);
      choice.selected = JSON.stringify(option) === JSON.stringify(selected);
      field.append(choice);
    });
    field.dataset.dtype = 'option';
  } else if (dtype === 'bool') {
    field = document.createElement('select');
    if (selected === null || selected === undefined) {
      const option = document.createElement('option');
      option.value = 'null'; option.textContent = 'None'; field.append(option);
    }
    [true, false].forEach(value => {
      const option = document.createElement('option');
      option.value = String(value); option.textContent = String(value);
      option.selected = selected === value; field.append(option);
    });
    field.dataset.dtype = dtype;
  } else if (dtype === 'list' || dtype === 'dict') {
    field = configurationCollectionEditor(item, selected);
    field.dataset.dtype = dtype;
  } else {
    field = document.createElement('input');
    field.type = ['int', 'float'].includes(dtype) ? 'number' : 'text';
    field.value = selected ?? '';
    field.dataset.dtype = dtype;
    if (dtype === 'float') field.step = 'any';
    else if (dtype === 'int') field.step = '1';
  }
  field.dataset.value = '1';
  field.dataset.minimum = item.minimum ?? '';
  field.dataset.maximum = item.maximum ?? '';
  field.addEventListener('input', () => {
    validateConfigurationField(field); updateConfigurationApproval();
    scheduleDraftSave();
  });
  field.addEventListener('change', () => {
    if (item.name?.startsWith('KW_')) {
      syncFileKeywordCard(item.display_name || item.name,
                          configurationEditorValue(field));
    }
    updateConfigurationApproval(); scheduleDraftSave();
  });
  return field;
}

function parseHeaderValues(value) {
  const text = value.trim();
  if (text.startsWith('[')) {
    try { return JSON.parse(text); } catch (error) { return text; }
  }
  return text;
}

function configurationFileEditor(item, previous) {
  // a definition without rules cannot identify files: an empty saved list
  //   (older drafts dropped rules without a card) falls back to the source
  const savedRules = previous.hkeys?.length ? previous.hkeys : item.hkeys || [];
  const holder = hkeyRuleEditor(savedRules, () => {
    scheduleDraftSave(); updateConfigurationApproval();
  });
  holder.classList.add('configuration-hkeys');
  return holder;
}

function hkeyRuleEditor(savedRules, changed = () => {}) {
  // rules: APERO keyword -> FITS card (the keyword's value) -> accepted values
  const holder = document.createElement('div');
  holder.className = 'hkey-rules';
  const keywords = fileKeywordChoices();
  const cardOf = name => keywords.find(item =>
    (item.display_name || item.name) === name)?.value || '';
  const rows = document.createElement('div');
  rows.className = 'hkey-rule-list';
  const headings = document.createElement('div');
  headings.className = 'file-hkey-headings';
  [words.aperoKeyword, words.fitsHeaderCard, words.acceptedCardValue, '']
    .forEach(text => {
      const heading = document.createElement('small');
      heading.textContent = text; headings.append(heading);
    });
  holder.readValue = () => [...rows.querySelectorAll('.file-hkey-row')]
    .map(row => ({
      keyword: row.querySelector('[data-apero-key]').value,
      header_key: row.querySelector('[data-header-key]').dataset.card ||
        cardOf(row.querySelector('[data-apero-key]').value),
      value: parseHeaderValues(row.querySelector('[data-header-value]').value)
    })).filter(rule => rule.keyword);
  const addRule = rule => {
    const row = document.createElement('div');
    row.className = 'file-hkey-row';
    const keyword = document.createElement('select');
    keyword.dataset.aperoKey = '1';
    keywords.forEach(item => {
      const option = document.createElement('option');
      option.value = item.display_name || item.name;
      option.textContent = option.value;
      keyword.append(option);
    });
    if (rule.keyword && ![...keyword.options].some(option =>
        option.value === rule.keyword)) {
      const option = document.createElement('option');
      option.value = rule.keyword; option.textContent = rule.keyword;
      keyword.append(option);
    }
    if (rule.keyword) keyword.value = rule.keyword;
    // the card is chosen in the same overlay as the raw header keys
    const card = document.createElement('button');
    card.type = 'button'; card.className = 'hkey-card';
    card.dataset.headerKey = '1';
    card.title = words.addHeader;
    const showCard = name => {
      card.dataset.card = name || '';
      card.textContent = name || words.searchHeaderCard;
      card.classList.toggle('is-empty', !name);
    };
    showCard(rule.header_key || cardOf(keyword.value));
    card.addEventListener('click', () => openHeaderPicker(picked => {
      showCard(picked.name);
      // the APERO keyword already reading this card, when there is one
      const known = keywords.find(item => item.value === picked.name);
      if (known) keyword.value = known.display_name || known.name;
      // one card per APERO keyword: every rule of this keyword follows
      syncFileKeywordCard(keyword.value, picked.name);
      changed();
    }));
    keyword.addEventListener('change', () => {
      showCard(cardOf(keyword.value)); changed();
    });
    const accepted = document.createElement('input');
    accepted.type = 'text'; accepted.dataset.headerValue = '1';
    accepted.value = Array.isArray(rule.value) ? JSON.stringify(rule.value) :
      rule.value ?? '';
    accepted.placeholder = words.acceptedCardValue;
    accepted.title = words.acceptedValuesHint;
    accepted.addEventListener('change', changed);
    const remove = document.createElement('button');
    remove.type = 'button'; remove.className = 'hkey-remove';
    remove.textContent = '\u00d7'; remove.title = words.remove;
    remove.addEventListener('click', () => { row.remove(); changed(); });
    row.append(keyword, card, accepted, remove);
    rows.append(row);
  };
  savedRules.forEach(addRule);
  const add = document.createElement('button');
  add.type = 'button'; add.className = 'hkey-add';
  add.textContent = '+ ' + words.addHeaderRule;
  add.addEventListener('click', () => {
    addRule({keyword: '', header_key: '', value: ''}); changed();
  });
  holder.append(headings, rows, add);
  return holder;
}

function fileKeywordChoices() {
  const definitions = new Map();
  for (const record of [...(configurationData.default_keywords || []),
    ...(configurationData.keywords || [])]) {
    if (!record.name?.startsWith('KW_')) continue;
    const value = configurationData.evaluated_keywords?.[record.name] || '';
    definitions.set(record.name, {name: record.name,
      display_name: record.name, value});
  }
  for (const item of configurationData.review.keywords || []) {
    definitions.set(item.display_name || item.name, item);
  }
  return [...definitions.values()].sort((first, second) =>
    first.name.localeCompare(second.name));
}

function syncFileKeywordCard(keywordName, cardName) {
  // a keyword's card changed in the keyword tab: update its file rules
  document.querySelectorAll('.file-hkey-row').forEach(row => {
    const keyword = row.querySelector('[data-apero-key]');
    const card = row.querySelector('[data-header-key]');
    if (keyword?.value === keywordName && card) {
      card.dataset.card = cardName || '';
      card.textContent = cardName || words.searchHeaderCard;
      card.classList.toggle('is-empty', !cardName);
    }
  });
}

function plainDescription(text) {
  // older drafts stored descriptions as source text: quoted python
  //   fragments, markdown headings or the "Undocumented" placeholder
  let value = String(text ?? '').trim();
  const pieces = [...value.matchAll(/'((?:[^'\\]|\\.)*)'|"((?:[^"\\]|\\.)*)"/g)];
  if (pieces.length && !value.replace(
      /'((?:[^'\\]|\\.)*)'|"((?:[^"\\]|\\.)*)"/g, '').trim()) {
    value = pieces.map(piece => piece[1] ?? piece[2]).join('');
  }
  if (value.startsWith('!!!')) return '';
  return value.replace(/^#+\s*/, '').trim();
}

function showConfigurationReview(result, draftItems = null) {
  const holder = document.getElementById('configuration-groups');
  const navigation = document.getElementById('configuration-navigation');
  navigation.replaceChildren(...configurationGroups(result).map(group => {
    const button = document.createElement('button'); button.type = 'button';
    button.textContent = group[1]; button.dataset.configView = group[0];
    button.classList.toggle('active', group[0] === configurationGroup);
    button.addEventListener('click', () => {
      configurationGroup = group[0];
      navigation.querySelectorAll('button').forEach(item =>
        item.classList.toggle('active', item === button));
      filterConfigurationRows(); updateAddDefinitionLabel();
    });
    return button;
  }));
  const completed = visibleSteps.find(step => step.id === 'configuration');
  const savedDraft = opened?.uiDraft?.configuration_items;
  const saved = draftItems || (savedDraft && Object.keys(savedDraft).length
    ? savedDraft : completed?.decision?.items) || {};
  suppressDraftSave = true;
  const missing = result.review?.missing_dprtypes || [];
  const warning = document.createElement('p');
  warning.className = 'configuration-warning';
  warning.hidden = !missing.length;
  warning.textContent = missing.length
    ? `DPRTYPEs requiring review: ${missing.join(', ')}` : '';
  holder.replaceChildren(warning, ...configurationGroups(result).map(group => {
    const [key, label, items] = group;
    const details = document.createElement('details');
    details.className = 'configuration-section';
    details.open = true;
    details.dataset.group = key;
    const summary = document.createElement('summary');
    summary.textContent = `${label} (${items.length})`;
    const headings = document.createElement('div');
    headings.className = 'configuration-headings';
    headings.dataset.group = key;
    const columns = {
      recipes: [words.aperoName, words.recipeShortname, words.inputDprtypes,
        words.recipeDescription],
      sequences: [words.aperoName, words.recipeDescription]
    }[key] || [words.aperoName, words.definitionValue];
    [...columns, words.keepDefinition, words.completed].forEach(text => {
      const heading = document.createElement('span');
      heading.textContent = text; headings.append(heading);
    });
    const rows = items.map((item, index) => {
      const previous = saved[key]?.find(value => value.name === item.name) || {};
      const row = document.createElement('div');
      row.className = 'configuration-item';
      row.dataset.name = item.name || `${key}-${index + 1}`;
      row.dataset.line = item.line || '';
      row.dataset.sequence = item.sequence || '';
      row.dataset.field = item.field || '';
      const editableFields = ['description', 'dtype', 'dtypei', 'minimum',
        'maximum', 'length', 'options', 'comment', 'shortname', 'recipes'];
      row.definitionEdits = Object.fromEntries(editableFields
        .filter(field => Object.hasOwn(previous, field))
        .map(field => [field, previous[field]]));
      // a saved description is only an edit when it differs from the source
      if (['files', 'recipes', 'sequences'].includes(key) &&
          Object.hasOwn(row.definitionEdits, 'description')) {
        const text = plainDescription(row.definitionEdits.description);
        if (text === (item.description || '')) {
          delete row.definitionEdits.description;
        } else row.definitionEdits.description = text;
      }
      const description = row.definitionEdits.description ??
        item.description ?? '';
      if (key === 'recipes') row.dataset.shortname = item.shortname;
      if (key === 'sequences') row.dataset.recipeList = JSON.stringify(item.recipes || []);
      const include = document.createElement('button');
      include.type = 'button'; include.dataset.include = '1';
      const initiallyIncluded = previous.included !== undefined
        ? previous.included : item.included !== false;
      setDefinitionDisposition(include, initiallyIncluded);
      include.addEventListener('click', () => {
        setDefinitionDisposition(include, !isDefinitionIncluded(include));
        updateConfigurationApproval(); scheduleDraftSave();
      });
      const name = document.createElement('button');
      name.type = 'button'; name.className = 'configuration-name';
      name.textContent = item.name || `${key}-${index + 1}`;
      setDefinitionHelp(name, item, key);
      name.addEventListener('click', () => showConfigurationDoc(item));
      let content;
      if (['constants', 'keywords'].includes(key) && item.field) {
        content = document.createElement('div');
        content.className = 'configuration-value';
        content.append(configurationValueEditor({...item, ...previous}, previous));
      } else if (key === 'files') {
        content = document.createElement('div');
        content.className = 'configuration-value';
        content.append(configurationFileEditor(item, previous));
      } else {
        content = document.createElement('div');
        content.className = 'configuration-description';
        const text = document.createElement('p');
        text.textContent = description || words.noDescription;
        text.classList.toggle('is-empty', !description);
        content.append(text);
      }
      // recipes: short name and input DPRTYPEs are their own columns
      const extraCells = [];
      if (key === 'recipes') {
        const shortname = document.createElement('div');
        shortname.className = 'configuration-cell configuration-shortname';
        shortname.textContent = row.definitionEdits.shortname ??
          item.shortname ?? '';
        const inputs = document.createElement('div');
        inputs.className = 'configuration-cell configuration-dprtypes';
        (item.input_dprtypes || []).forEach(dprtype => {
          const chip = document.createElement('span');
          chip.className = 'dprtype-chip';
          chip.classList.toggle('is-missing',
            (item.missing_dprtypes || []).includes(dprtype));
          chip.textContent = dprtype;
          if (chip.classList.contains('is-missing')) {
            chip.title = words.unavailable;
          }
          inputs.append(chip);
        });
        extraCells.push(shortname, inputs);
      }
      const edit = document.createElement('button'); edit.type = 'button';
      edit.className = 'configuration-edit'; edit.textContent = words.editDefinition;
      edit.addEventListener('click', () => openDefinitionEditor(key, item));
      content.append(edit);
      if (key === 'sequences') {
        row.definitionEdits.recipes = previous.recipes ?? item.recipes ?? [];
        row.dataset.recipeList = JSON.stringify(row.definitionEdits.recipes);
      }
      const confirmLabel = document.createElement('span');
      confirmLabel.className = 'configuration-confirm-label';
      confirmLabel.textContent = words.completed;
      const confirm = document.createElement('input');
      confirm.type = 'checkbox'; confirm.dataset.confirm = '1';
      confirm.hidden = true;
      confirm.checked = previous.confirmed === true || item.confirmed === true;
      const confirmButton = document.createElement('button');
      confirmButton.type = 'button'; confirmButton.dataset.confirmButton = '1';
      const showConfirmation = () => {
        confirmButton.textContent = confirm.checked ? words.completed : words.markComplete;
        confirmButton.setAttribute('aria-pressed', String(confirm.checked));
        confirmButton.classList.toggle('is-complete', confirm.checked);
      };
      showConfirmation();
      confirmButton.addEventListener('click', () => {
        confirm.checked = !confirm.checked;
        confirm.dispatchEvent(new Event('change', {bubbles: true}));
      });
      confirm.addEventListener('change', () => {
        showConfirmation(); updateConfigurationApproval(); scheduleDraftSave();
      });
      include.addEventListener('change', () => {
        updateConfigurationApproval(); scheduleDraftSave();
      });
      const status = document.createElement('label');
      status.className = 'configuration-status';
      status.append(confirm, confirmButton);
      if (['recipes', 'sequences'].includes(key)) {
        const disabled = document.createElement('button');
        disabled.type = 'button';
        disabled.dataset.disabled = '1';
        disabled.dataset.state = previous.disabled ?? item.disabled ?? false
          ? 'disabled' : 'enabled';
        disabled.textContent = disabled.dataset.state === 'disabled'
          ? words.disabledDefinition : words.definitionEnabled;
        disabled.classList.toggle('is-disabled',
          disabled.dataset.state === 'disabled');
        disabled.title = words.toggleDefinitionState;
        disabled.addEventListener('click', () => {
          disabled.dataset.state = disabled.dataset.state === 'enabled'
            ? 'disabled' : 'enabled';
          disabled.textContent = disabled.dataset.state === 'disabled'
            ? words.disabledDefinition : words.definitionEnabled;
          disabled.classList.toggle('is-disabled',
            disabled.dataset.state === 'disabled');
          filterConfigurationRows(); scheduleDraftSave();
        });
        content.append(disabled);
      }
      row.append(name, ...extraCells, content, include, status);
      return row;
    });
    details.append(summary, headings, ...rows);
    return details;
  }));
  document.getElementById('configuration-review').hidden = false;
  updateAddDefinitionLabel();
  updateConfigurationApproval();
  suppressDraftSave = false;
}

document.getElementById('show-reviewed-definitions').addEventListener('change', event => {
  showReviewedDefinitions = event.target.checked; filterConfigurationRows();
});
document.getElementById('show-removed-definitions').addEventListener('change', event => {
  showRemovedDefinitions = event.target.checked; filterConfigurationRows();
});

function updateAddDefinitionLabel() {
  // "+ Add constant", "+ Add keyword", ... for the open tab
  const button = document.getElementById('add-definition');
  const key = 'add' + configurationGroup[0].toUpperCase() +
    configurationGroup.slice(1);
  button.textContent = '+ ' + (words[key] || words.addDefinition);
}

document.getElementById('add-definition').addEventListener('click', () =>
  openDefinitionEditor(configurationGroup));

async function openDefinitionEditor(group, item = null) {
  if (!opened || !configurationData) return;
  const addButton = document.getElementById('add-definition');
  addButton.disabled = true;
  try {
    if (!await saveDraftNow()) return;
  } finally {
    addButton.disabled = false;
  }
  const draft = configurationItems();
  const saved = item ? draft[group].find(row => row.name === item.name) || {} : {};
  const existing = item ? {...item, ...saved} : {};
  const rows = configurationData.review[group];
  const records = group === 'keywords' ? configurationData.keywords :
    configurationData.default_constants;
  const groups = [...new Set([...(records || []).map(row => row.group),
    ...rows.map(row => row.group)].filter(Boolean))].sort();
  const types = ['str', 'int', 'float', 'bool', 'list', 'dict'];
  const fields = {
    constants: ['name', 'group', 'dtype', 'dtypei', 'value', 'description',
      'minimum', 'maximum', 'length', 'options'],
    keywords: item ? ['name', 'group', 'value', 'comment', 'description'] :
      ['name', 'group', 'dtype', 'value', 'comment', 'description'],
    files: ['name', 'hkeys', 'description'],
    recipes: ['name', 'shortname', 'description'],
    sequences: ['name', 'recipes', 'description']
  }[group];
  const controls = new Map();
  const form = document.createElement('form'); form.className = 'definition-form';
  const fieldHelp = {name: words.nameHelp, description: words.descriptionHelp,
    minimum: words.limitsHelp, maximum: words.limitsHelp,
    length: words.limitsHelp, options: words.optionsHelp,
    shortname: words.shortnameHelp, group: words.groupHelp};
  const fieldTitle = {name: words.aperoName, group: words.fieldGroup,
    dtype: words.fieldType, dtypei: words.fieldElementType,
    value: words.definitionValue, description: words.recipeDescription,
    minimum: words.fieldMinimum, maximum: words.fieldMaximum,
    length: words.fieldLength, options: words.fieldOptions,
    comment: words.fieldComment, hkeys: words.fieldHeaderRules,
    shortname: words.recipeShortname, recipes: words.fieldRecipes};
  // composite editors hold buttons: a <label> would forward clicks to them
  const wideFields = ['description', 'options', 'hkeys', 'recipes'];
  fields.forEach(field => {
    const label = document.createElement('div');
    label.className = 'definition-field'; label.dataset.field = field;
    label.classList.toggle('is-wide', wideFields.includes(field) ||
      (field === 'value' && ['list', 'dict'].includes(existing.dtype)));
    const title = document.createElement('span');
    title.className = 'definition-label';
    title.textContent = fieldTitle[field] || field;
    label.append(title);
    if (fieldHelp[field]) {
      const help = document.createElement('small');
      help.textContent = fieldHelp[field]; label.append(help);
    }
    let input;
    const choices = ['dtype', 'dtypei'].includes(field) ? types.slice() : null;
    if (field === 'group') {
      input = document.createElement('input'); input.type = 'search';
      const choices = document.createElement('datalist');
      choices.id = `definition-groups-${Math.random().toString(36).slice(2)}`;
      (groups.length ? groups : ['raw']).forEach(value => {
        const option = document.createElement('option'); option.value = value;
        choices.append(option);
      });
      input.setAttribute('list', choices.id); label.append(choices);
    } else
    if (choices) {
      input = document.createElement('select');
      if (field === 'dtypei') choices.unshift('');
      choices.forEach(value => {
        const option = document.createElement('option');
        option.value = value; option.textContent = value; input.append(option);
      });
    } else if (field === 'hkeys') {
      input = definitionHkeyEditor(existing.hkeys);
    } else if (group === 'keywords' && field === 'value') {
      input = document.createElement('input');
      input.type = 'text'; input.placeholder = words.searchHeaderCard;
      const choose = document.createElement('button'); choose.type = 'button';
      choose.textContent = words.addHeader;
      choose.addEventListener('click', () => openHeaderPicker(card => {
        input.value = card.name;
      }));
      if (item && existing.value !== undefined && existing.value !== null) {
        input.value = String(existing.value);
      }
      const line = document.createElement('div');
      line.className = 'definition-inline';
      controls.set(field, input); line.append(input, choose);
      form.append(label); label.append(line);
      return;
    } else if (field === 'recipes') {
      input = definitionRecipePicker(existing.recipes, Boolean(item), item?.recipes);
    } else if (field === 'options') {
      const optionType = ['int', 'float', 'bool'].includes(existing.dtype)
        ? existing.dtype : 'str';
      input = configurationCollectionEditor({dtype: 'list', dtypei: optionType},
        existing.options || []);
    } else {
      input = document.createElement(['description', 'hkeys', 'options'].includes(field)
        ? 'textarea' : 'input');
      if (['minimum', 'maximum', 'length'].includes(field)) {
        input.type = 'number'; input.step = 'any';
      }
      if (field === 'hkeys') input.value = '{}';
      if (field === 'options') input.value = '[]';
    }
    if (item && !input.readValue) {
      const value = field === 'name' ? (item.display_name || item.name) : existing[field];
      if (value !== undefined && value !== null) input.value = String(value);
      if (field === 'name' || field === 'group') input.readOnly = true;
    }
    controls.set(field, input); label.append(input); form.append(label);
  });
  const dtypeControl = controls.get('dtype');
  if (group === 'constants' && dtypeControl && controls.has('value')) {
    const changeValueType = (initialValue = undefined) => {
      const old = controls.get('value');
      const dtype = dtypeControl.value;
      let input;
      if (['list', 'dict'].includes(dtype)) {
        input = configurationCollectionEditor({dtype,
          dtypei: controls.get('dtypei').value || 'str'},
          initialValue ?? (dtype === 'list' ? [] : {}));
      } else if (dtype === 'bool') {
        input = document.createElement('select');
        [true, false].forEach(value => {
          const option = document.createElement('option');
          option.value = String(value); option.textContent = String(value);
          input.append(option);
        });
      } else {
        input = document.createElement('input');
        input.type = ['int', 'float'].includes(dtype) ? 'number' : 'text';
        input.step = dtype === 'int' ? '1' : 'any';
      }
      old.replaceWith(input); controls.set('value', input);
      if (initialValue !== undefined && !input.readValue) input.value = String(initialValue ?? '');
    };
    dtypeControl.addEventListener('change', () => changeValueType());
    controls.get('dtypei').addEventListener('change', () => changeValueType());
    if (item) changeValueType(existing.value);
  }
  const titleKey = (item ? 'edit' : 'add') + group[0].toUpperCase() +
    group.slice(1);
  GUI.dialog({id: 'add-definition-dialog',
    title: words[titleKey] || (item ? words.editDefinition :
      words.addDefinition),
    body: '<div id="definition-form-holder"></div><p id="definition-error"></p>',
    wide: true, buttons: [{label: words.add, cls: 'primary', onclick: async close => {
      try {
        const values = {};
        controls.forEach((input, field) => {
          if (field === 'recipes') {
            values[field] = input.readValue();
          } else if (['hkeys', 'options'].includes(field) && input.readValue) {
            values[field] = input.readValue();
            if (field === 'options' && !values[field].length) values[field] = null;
          } else if (['hkeys', 'options'].includes(field)) {
            values[field] = JSON.parse(input.value || (field === 'hkeys' ? '{}' : '[]'));
          } else if (['minimum', 'maximum', 'length'].includes(field)) {
            values[field] = input.value === '' ? null : Number(input.value);
          } else { values[field] = input.readValue ? input.readValue() : input.value; }
        });
        if (group === 'constants') {
          const dtype = values.dtype;
          if (['int', 'float'].includes(dtype)) values.value = Number(values.value);
          if (dtype === 'bool') values.value = values.value === 'true';
          if (values.options && ['int', 'float'].includes(dtype)) {
            values.options = values.options.map(option => Number(option));
          } else if (values.options && dtype === 'bool') {
            values.options = values.options.map(option => String(option) === 'true');
          }
          if (['list', 'dict'].includes(dtype) && typeof values.value === 'string') {
            values.value = JSON.parse(values.value);
          }
        }
        if (item) {
          const current = draft[group].find(row => row.name === item.name);
          Object.assign(current, values, {name: item.name, confirmed: false});
          showConfigurationReview(configurationData, draft);
          if (group === 'keywords') {
            syncFileKeywordCard(item.display_name || item.name, values.value);
          }
          scheduleDraftSave(); close(); return;
        }
        const result = await post('/api/add-definition', {...inputs(),
          revision: opened.revision, group, values});
        opened.revision = result.revision; configurationData = result.result;
        showConfigurationReview(configurationData);
        close();
      } catch (error) {
        document.getElementById('definition-error').textContent = error.message;
      }
    }}, {label: words.done}]});
  document.getElementById('definition-form-holder').append(form);
}

function definitionHkeyEditor(existing = null) {
  return hkeyRuleEditor(existing?.length ? existing :
    [{keyword: '', header_key: '', value: ''}]);
}

function definitionRecipePicker(selected = [], useShortnames = false, original = []) {
  // two boxes: the sequence (in run order) and the recipes not in it; a
  //   click moves a recipe from one box to the other
  const holder = document.createElement('div');
  holder.className = 'sequence-picker';
  const recipes = (configurationData.review.recipes || []).map(recipe => ({
    value: useShortnames ? recipe.shortname : recipe.variable,
    label: recipe.shortname, title: recipe.name}));
  const known = new Set(recipes.map(recipe => recipe.value));
  [...new Set([...original, ...selected])].filter(name => !known.has(name))
    .forEach(name => recipes.push({value: name, label: name, title: name}));
  const byValue = new Map(recipes.map(recipe => [recipe.value, recipe]));
  const chosen = selected.filter(name => byValue.has(name));
  const box = (title, className) => {
    const section = document.createElement('section');
    section.className = `sequence-box ${className}`;
    const heading = document.createElement('h4');
    heading.textContent = title;
    const cards = document.createElement('div');
    cards.className = 'sequence-cards';
    section.append(heading, cards);
    return [section, cards];
  };
  const [addedBox, addedCards] = box(words.addedRecipes, 'is-added');
  const [availableBox, availableCards] = box(words.availableRecipes,
                                             'is-available');
  const search = document.createElement('input'); search.type = 'search';
  search.placeholder = words.searchRecipes;
  availableBox.insertBefore(search, availableCards);
  const help = document.createElement('small');
  help.textContent = words.sequencePickerHelp;
  const card = (recipe, index = null) => {
    const button = document.createElement('button'); button.type = 'button';
    button.className = 'sequence-card';
    button.textContent = index === null ? recipe.label
      : `${index + 1}. ${recipe.label}`;
    button.title = recipe.title;
    return button;
  };
  const render = () => {
    addedCards.replaceChildren(...chosen.map((value, index) => {
      const button = card(byValue.get(value), index);
      button.addEventListener('click', () => {
        chosen.splice(index, 1); render();
      });
      return button;
    }));
    if (!chosen.length) {
      const empty = document.createElement('p');
      empty.className = 'muted'; empty.textContent = '\u2014';
      addedCards.append(empty);
    }
    const query = search.value.toLowerCase().trim();
    availableCards.replaceChildren(...recipes.filter(recipe =>
      !chosen.includes(recipe.value) && (!query ||
        `${recipe.label} ${recipe.title}`.toLowerCase().includes(query)))
      .map(recipe => {
        const button = card(recipe);
        button.addEventListener('click', () => {
          chosen.push(recipe.value); render();
        });
        return button;
      }));
  };
  search.addEventListener('input', render);
  holder.readValue = () => chosen.slice();
  holder.append(help, addedBox, availableBox);
  render();
  return holder;
}

function renderStageActivity(step) {
  const panel = document.getElementById('stage-activity');
  const summary = document.getElementById('stage-activity-summary');
  const edit = document.getElementById('edit-stage');
  const complete = step.status === 'completed' || step.status === 'skipped';
  const status = document.createElement('p');
  status.className = 'activity-status';
  status.textContent = `${words.visible}: ${words[step.status] || step.status}`;
  summary.replaceChildren(status);
  if (step.decision && Object.keys(step.decision).length) {
    if (step.id === 'raw') {
      const table = document.createElement('dl');
      const classifications = step.decision.classifications || {};
      const groups = {};
      Object.entries(classifications).forEach(([filename, dprtype]) => {
        groups[dprtype] = [...(groups[dprtype] || []), filename];
      });
      Object.entries(groups).forEach(([dprtype, files]) => {
        const term = document.createElement('dt'); term.textContent = dprtype;
        const description = document.createElement('dd');
        description.textContent = files.join(', ');
        table.append(term, description);
      });
      summary.append(table);
    } else if (step.id === 'scaffold') {
      const list = document.createElement('ul');
      (step.decision.scaffold?.files || []).forEach(filename => {
        const row = document.createElement('li'); row.textContent = filename;
        list.append(row);
      });
      summary.append(list);
    } else {
      const decision = document.createElement('pre');
      decision.className = 'activity-record';
      decision.textContent = JSON.stringify(step.decision, null, 2);
      summary.append(decision);
    }
  }
  const attempts = Array.isArray(step.activity) ? step.activity : [];
  attempts.forEach(attempt => {
    const record = document.createElement('article');
    record.className = 'activity-attempt';
    const command = document.createElement('code');
    command.textContent = attempt.command || attempt.runfile ||
      `${words.activity} ${attempt.attempt_id || ''}`;
    const metadata = document.createElement('small');
    metadata.textContent = [attempt.status,
      attempt.returncode === null ? '' : `exit ${attempt.returncode}`,
      attempt.finished || attempt.started || ''].filter(Boolean).join(' | ');
    record.append(command, metadata);
    summary.append(record);
  });
  edit.hidden = !complete;
  panel.hidden = !opened;
}

function selectStage(step) {
  currentStage = step.id;
  scheduleDraftSave();
  renderStageActivity(step);
  showTopPanel(step.id === 'workspace' ? 'workspace' : 'stage');
  stageList.querySelectorAll('li').forEach(item =>
    item.classList.toggle('selected', item.dataset.stage === step.id));
  const item = stageItems.get(step.id);
  const complete = step.status === 'completed' || step.status === 'skipped';
  scanSection.hidden = !(opened && step.id === 'raw');
  document.getElementById('raw-completed-actions').hidden = !complete;
  scanButton.disabled = scanSection.hidden || !selectedCards().length ||
    !identityCards().length;
  document.getElementById('scaffold-panel').hidden = step.id !== 'scaffold';
  document.getElementById('prepare-scaffold').hidden = complete;
  const confirmScaffold = document.getElementById('confirm-scaffold');
  const scaffoldPreview = document.getElementById('scaffold-preview');
  if (confirmScaffold) confirmScaffold.hidden = true;
  if (scaffoldPreview) {
    scaffoldPreview.hidden = true;
    if (complete && step.decision?.scaffold) {
      renderScaffoldPreview(step.decision.scaffold, false);
    }
  }
  document.getElementById('edit-scaffold').hidden = !complete;
  document.getElementById('next-scaffold').hidden = !complete;
  document.getElementById('configuration-panel').hidden =
    step.id !== 'configuration';
  document.getElementById('prepare-configuration').hidden = complete;
  document.getElementById('next-configuration').hidden = !complete ||
    !configurationData || configurationSetupPending;
  const configurationLoading = document.getElementById(
    'configuration-loading');
  configurationLoading.hidden = step.id !== 'configuration' ||
    Boolean(configurationData) || !configurationSetupPending;
  configurationLoading.setAttribute('aria-busy',
    String(configurationLoading.hidden === false));
  document.getElementById('configuration-review').hidden =
    !configurationData;
  document.getElementById('approve-configuration').hidden = complete;
  stageActions.hidden = ['raw', 'scaffold', 'configuration'].includes(step.id);
  stageActionsTitle.textContent = item ? item.querySelector('span').textContent
    : step.id;
  document.getElementById('stage-purpose').textContent = stagePurpose[step.id]
    || '';
  document.getElementById('prepare-stage').hidden = complete ||
    executionStages.has(step.id);
  const detectorSettings = document.getElementById('detector-settings');
  if (detectorSettings) {
    // the settings form belongs to one stage
    if (detectorSettings.dataset.stage !== step.id) {
      detectorSettings.replaceChildren();
    }
    detectorSettings.hidden = !staticStages.has(step.id);
  }
  // checkpoint controls appear once the stage lists its steps
  document.getElementById('checkpoint-controls').hidden = true;
  document.getElementById('checkpoint-details').hidden = true;
  document.getElementById('stage-walkthrough').hidden = true;
  const setup = document.getElementById('stage-setup');
  setup.hidden = !staticStages.has(step.id);
  setup.open = true;
  stageSteps = {steps: [], checkpoints: []};
  stageRunning = false; setupOpenedByUser = false;
  document.getElementById('stage-running').hidden = true;
  stagePlots.hidden = false;
  document.getElementById('stage-steps-panel').hidden = true;
  lastStageLog = null;
  if (staticStages.has(step.id)) {
    runStageButton.disabled = !detectorSettings.children.length;
  }
  const stageLoading = document.getElementById('stage-loading');
  stageLoading.hidden = !staticStages.has(step.id) ||
    Boolean(detectorSettings.children.length) || !detectorSetupPending;
  stageLoading.setAttribute('aria-busy',
    String(stageLoading.hidden === false));
  document.getElementById('approve-stage-result').hidden = true;
  document.getElementById('stage-activity').open = false;
  // a completed execution stage can be run again (it is reopened first)
  runStageButton.hidden = !executionStages.has(step.id);
  document.getElementById('next-stage').hidden = !complete;
  stageMessage.textContent = '';
  stageConsole.hidden = true;
  stagePlots.replaceChildren();
  if (logTimer) clearTimeout(logTimer);
  if (step.id === 'configuration' && !configurationData &&
      !configurationSetupPending) {
    setTimeout(() => {
      if (opened && currentStage === 'configuration' &&
          !configurationData && !configurationSetupPending) {
        document.getElementById('prepare-configuration').click();
      }
    }, 0);
  }
  // a refreshed stage keeps its settings: list its steps again
  if (staticStages.has(step.id) && detectorSettings.children.length) {
    loadStageSteps();
  }
  document.getElementById('stage-parameters').hidden = true;
  document.getElementById('processing-steps').hidden = true;
  processingSteps = []; fileSteps = [];
  if (parameterStages.has(step.id)) {
    loadStageParameters();
    // the latest run (steps, plots) to review before running again
    pollStageLog();
  }
  if (staticStages.has(step.id) &&
      !detectorSettings.children.length && !detectorSetupPending) {
    setTimeout(() => {
      if (opened && currentStage === step.id &&
          !detectorSettings.children.length && !detectorSetupPending) {
        document.getElementById('prepare-stage').click();
      }
    }, 0);
  }
  if (step.id === 'raw') {
    document.querySelector('.scan').scrollIntoView({block: 'nearest'});
    const indexButton = document.getElementById('index-headers');
    if (!document.getElementById('header-index').children.length &&
        !indexButton.disabled) {
      indexButton.click();
    }
  }
}

function inputs() {
  const data = new FormData(form);
  return {
    workspace: data.get('workspace'), instrument: data.get('instrument'),
    base: data.get('base'), raw: data.get('raw'),
    protect: data.get('protect').split('\n').map(value => value.trim())
      .filter(Boolean)
  };
}

function showStages(steps) {
  visibleSteps = steps.slice();
  // The left rail is the authoritative visibility boundary. Top tabs only
  // become active when at least one of their matching stages is visible.
  const displayed = steps.length ? steps : [{id: 'workspace', status: 'pending'}];
  const visibleStages = new Set(displayed.map(step => step.id));
  topTabs.forEach(button => {
    const group = topTabStages[button.dataset.topTab];
    const enabled = ['info', 'docs'].includes(button.dataset.topTab) ||
      (Array.isArray(group) && group.some(stage => visibleStages.has(stage)));
    button.disabled = !enabled;
    button.setAttribute('aria-disabled', String(!enabled));
    if (!enabled) button.classList.remove('active');
  });
  if (![...topTabs].some(button => button.classList.contains('active'))) {
    document.querySelector('[data-top-tab="info"]').classList.add('active');
  }
  const items = displayed.map(step => {
    const item = stageItems.get(step.id);
    if (!item) return null;
    item.hidden = false;
    item.classList.add('visible');
    item.onclick = () => selectStage(step);
    const implemented = ['workspace', 'raw', 'scaffold', 'configuration',
      'detector_static', 'preprocess', 'ref_pre_wave', 'night_pre_wave',
      'extract_lamps', 'static_wave', 'ref_post_wave', 'night_post_wave',
      'review', 'publish'].includes(step.id);
    const status = `${words.visible}: ${words[step.status]}`;
    item.querySelector('small').textContent = implemented ? status
      : `${status} - ${words.unavailable}`;
    return item;
  }).filter(Boolean);
  stageList.replaceChildren(...items);
  const workspaceComplete = steps.some(step =>
    step.id === 'workspace' && step.status === 'completed');
  const rawVisible = steps.some(step => step.id === 'raw');
  const rawComplete = steps.some(step => step.id === 'raw' &&
    ['completed', 'skipped'].includes(step.status));
  scanSection.hidden = !(opened && workspaceComplete && rawVisible &&
    !rawComplete);
  scanButton.disabled = scanSection.hidden || !selectedCards().length ||
    !identityCards().length;
  if (opened && rawVisible && !currentStage) {
    const rawStep = visibleSteps.find(step => step.id === 'raw');
    if (rawStep) selectStage(rawStep);
  }
}

function showError(message, title = null) {
  const text = message || words.failure;
  GUI.dialog({id: 'onboarding-error', title: title || words.errorTitle,
    body: '<p>' + GUI.esc(text) + '</p>', narrow: true,
    buttons: [{label: words.done, cls: 'primary'}]});
  return text;
}

async function post(route, data) {
  let response;
  try {
    response = await fetch(route, {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({...data, csrf: token}), cache: 'no-store'
    });
  } catch (error) {
    throw new Error(words.serverUnavailable || words.requestUnavailable);
  }
  let result;
  try {
    result = await response.json();
  } catch (error) {
    throw new Error(response.ok ? words.failure : words.serverUnavailable);
  }
  if (!response.ok) {
    const message = result.error || (response.status === 409
      ? words.staleWorkspace || words.changed : words.failure);
    const error = new Error(message);
    error.data = result;
    error.status = response.status;
    throw error;
  }
  return result;
}

function replaceProtectedRoots(values) {
  protectedRoots.replaceChildren();
  values.forEach(value => addProtectedRoot(value));
  syncProtectedRoots();
}

function showOpenedWorkspace(result) {
  pending = false;
  configurationSetupPending = false;
  detectorSetupPending = false;
  configurationData = null;
  headerIndexCards = [];
  opened = {workspace_id: result.workspace_id, revision: result.revision,
    uiDraft: result.ui_draft || {}};
  document.getElementById('detector-settings').replaceChildren();
  showStages(result.steps);
  restoreDraft(opened.uiDraft);
  if (!currentStage && result.steps.length) {
    selectStage(result.steps[0]);
  }
  document.getElementById('workspace-state').textContent =
    `${words.open} - ${words.revision}: ${result.revision}`;
}

function confirmWorkspaceReset(existing, data) {
  GUI.dialog({id: 'workspace-reset-confirm', title: words.resetAction, body:
    '<p>' + GUI.esc(words.resetWarning) + '</p>' +
    '<input id="workspace-reset-confirmation" type="text" ' +
    'autocomplete="off" placeholder="RESET">', narrow: true,
    buttons: [{label: words.cancelLabel, onclick: close => close()},
      {label: words.resetAction, cls: 'danger', onclick: async close => {
        const confirmation = document.getElementById(
          'workspace-reset-confirmation').value;
        if (confirmation !== 'RESET') {
          GUI.toast(words.resetConfirm);
          return;
        }
        try {
          const result = await post('/api/reset-workspace', {
            ...data, workspace_id: existing.workspace_id, confirmation});
          close();
          showOpenedWorkspace(result);
        } catch (error) {
          GUI.toast(error.message || words.failure);
        }
      }}]});
}

function chooseExistingWorkspace(existing, data) {
  const saved = {...data, workspace: data.workspace, raw: existing.raw,
    instrument: existing.instrument, base: existing.base_instrument,
    protect: existing.protected_roots || []};
  const restoreInputs = () => {
    form.elements.namedItem('raw').value = saved.raw;
    form.elements.namedItem('instrument').value = saved.instrument;
    form.elements.namedItem('base').value = saved.base;
    replaceProtectedRoots(saved.protect);
  };
  GUI.dialog({id: 'workspace-existing', title: words.existingTitle,
    body: '<p>' + GUI.esc(words.existingMessage) + '</p>', narrow: true,
    buttons: [{label: words.cancelLabel, onclick: close => close()},
      {label: words.resetAction, onclick: close => {
        restoreInputs();
        close();
        confirmWorkspaceReset(existing, saved);
      }},
      {label: words.openExisting, cls: 'primary', onclick: close => {
        restoreInputs();
        close();
        form.requestSubmit(form.querySelector('button[value="open"]'));
      }}]});
}

function openDirectoryPicker(start, selected, selectFile = false) {
  let current = '';
  const body = `<div class="directory-picker">
    <div class="picker-path"><input id="directory-path" type="text"
      autocomplete="off" spellcheck="false"><button type="button"
      id="directory-up">&#8593;</button><button type="button"
      id="directory-home">Home</button></div>
    <div id="directory-list" class="picker-list" role="listbox"></div>
    <p id="directory-picker-message" role="status"></p>
  </div>`;
  GUI.dialog({id: 'directory-picker', title: words.browse, body,
    narrow: true, buttons: [
      {label: words.cancel, onclick: close => close()},
      {label: words.chooseDirectory, cls: 'primary', onclick: close => {
        if (!current) return;
        if (selectFile) return;
        selected(current);
        close();
      }}
    ]});
  const load = async (path, retryParent = true) => {
    const pathInput = document.getElementById('directory-path');
    const list = document.getElementById('directory-list');
    const pickerMessage = document.getElementById('directory-picker-message');
    pickerMessage.textContent = '';
    try {
      const result = await post('/api/directories', {
        path: path || '', include_files: selectFile});
      current = result.path;
      pathInput.value = current;
      const directories = result.entries.map(entry => {
        const button = document.createElement('button');
        button.type = 'button';
        button.textContent = entry.name;
        button.addEventListener('click', () => load(entry.path));
        return button;
      });
      const files = (result.files || []).map(entry => {
        const button = document.createElement('button');
        button.type = 'button';
        button.textContent = entry.name;
        button.className = 'picker-file';
        button.addEventListener('click', () => {
          GUI.closeDialog('directory-picker');
          selected(entry.path);
        });
        return button;
      });
      list.replaceChildren(...directories, ...files);
    } catch (error) {
      if (retryParent && path) {
        const parent = path.split('/').slice(0, -1).join('/') || '/';
        await load(parent, false);
        return;
      }
      pickerMessage.textContent = error.message;
    }
  };
  document.getElementById('directory-up').addEventListener('click', () => {
    load(current.split('/').slice(0, -1).join('/') || '/');
  });
  document.getElementById('directory-home').textContent = words.home;
  document.getElementById('directory-home').addEventListener('click', () =>
    load(''));
  document.getElementById('directory-path').addEventListener('keydown', event => {
    if (event.key === 'Enter') {
      event.preventDefault();
      load(event.currentTarget.value);
    }
  });
  load(start || '');
  if (selectFile) {
    document.querySelector('#directory-picker .gui-dialog-foot .primary').hidden = true;
  }
}

const protectedRoots = document.getElementById('protected-roots');
const protectedValue = form.elements.namedItem('protect');

function syncProtectedRoots() {
  protectedValue.value = [...protectedRoots.querySelectorAll('input')]
    .map(input => input.value.trim()).filter(Boolean).join('\n');
}

function addProtectedRoot(value = '') {
  const row = document.createElement('div');
  row.className = 'protected-root-row';
  const input = document.createElement('input');
  input.type = 'text';
  input.value = value;
  input.placeholder = '/path/to/protected/directory';
  input.addEventListener('input', syncProtectedRoots);
  const browse = document.createElement('button');
  browse.type = 'button';
  browse.innerHTML = '&#128193;';
  browse.title = words.browse;
  browse.setAttribute('aria-label', words.browse);
  browse.addEventListener('click', () =>
    openDirectoryPicker(input.value, directory => {
      input.value = directory;
      syncProtectedRoots();
      input.dispatchEvent(new Event('input', {bubbles: true}));
    }));
  const remove = document.createElement('button');
  remove.type = 'button';
  remove.innerHTML = '&times;';
  remove.title = words.remove;
  remove.setAttribute('aria-label', words.remove);
  remove.addEventListener('click', () => {
    const changed = Boolean(input.value.trim());
    row.remove();
    syncProtectedRoots();
    if (changed) protectedValue.dispatchEvent(new Event('input', {bubbles: true}));
  });
  row.append(input, browse, remove);
  protectedRoots.append(row);
  syncProtectedRoots();
}

const initialProtectedRoots = protectedValue.value.split('\n').filter(Boolean);
initialProtectedRoots.forEach(addProtectedRoot);
document.getElementById('add-protected-root').addEventListener('click', () => {
  addProtectedRoot();
  protectedRoots.lastElementChild.querySelector('input').focus();
});
document.querySelectorAll('[data-browse-target]').forEach(button =>
  button.addEventListener('click', () => {
    const input = form.elements.namedItem(button.dataset.browseTarget);
    openDirectoryPicker(input.value, directory => {
      input.value = directory;
      input.dispatchEvent(new Event('input', {bubbles: true}));
      input.dispatchEvent(new Event('change', {bubbles: true}));
    });
  }));

form.elements.namedItem('workspace').addEventListener('change', async event => {
  const selected = event.currentTarget.value.trim();
  if (!selected) return;
  const selectedGeneration = generation;
  try {
    const result = await post('/api/workspace-info', {workspace: selected});
    if (selectedGeneration !== generation ||
        form.elements.namedItem('workspace').value.trim() !== selected) return;
    if (result.status === 'workspace') {
      chooseExistingWorkspace(result, inputs());
    } else if (result.status === 'nonempty') {
      message.textContent = showError(words.nonemptyWorkspace);
    }
  } catch (error) {
    if (selectedGeneration === generation) {
      message.textContent = showError(error.message || words.failure);
    }
  }
});
// the documentation (package Markdown rendered by the server, the same
// source as the ARI apero_new_inst page); anchors follow docs.anchor:
// step-<stage>, constants, const-group-<GROUP>, const-<GROUP.NAME>
function docsAnchor(kind, name) {
  if (kind === 'step') return `step-${name}`;
  if (kind === 'group') return `const-group-${name}`;
  if (kind === 'const') return `const-${name}`;
  return name || 'overview';
}

let docsLoading = null;

function loadDocs() {
  if (docsLoading) return docsLoading;
  const contents = document.getElementById('docs-contents');
  const holder = document.getElementById('docs-sections');
  docsLoading = post('/api/docs', {}).then(result => {
    const heading = document.createElement('h2');
    heading.textContent = words.docsContents;
    const list = document.createElement('ul');
    const sections = (result.sections || []).map(section => {
      const entry = document.createElement('li');
      const link = document.createElement('a');
      link.href = `#${section.id}`; link.textContent = section.title;
      entry.append(link); list.append(entry);
      const article = document.createElement('article');
      article.className = 'docs-section';
      article.dataset.section = section.id;
      article.innerHTML = section.html;
      if (section.stage) {
        // jump from the documentation to the step itself
        const open = document.createElement('button');
        open.type = 'button'; open.className = 'docs-open-step';
        open.textContent = words.openStep;
        open.addEventListener('click', () => openStage(section.stage));
        article.querySelector('h2, h3')?.after(open);
      }
      return article;
    });
    contents.replaceChildren(heading, list);
    holder.replaceChildren(...sections);
    holder.setAttribute('aria-busy', 'false');
  }).catch(error => {
    docsLoading = null;
    holder.setAttribute('aria-busy', 'false');
    showError(error.message || words.failure);
  });
  return docsLoading;
}

async function openDocs(anchor) {
  document.getElementById('config-item-doc').hidden = true;
  showTopPanel('docs');
  topTabs.forEach(tab => tab.classList.toggle('active',
    tab.dataset.topTab === 'docs'));
  await loadDocs();
  const target = anchor ? document.getElementById(anchor) : null;
  // a long jump: no smooth scrolling
  (target || document.getElementById('docs-panel'))
    .scrollIntoView({block: 'start'});
}

function openStage(stage) {
  const target = [...stageList.querySelectorAll('li')].find(item =>
    item.dataset.stage === stage);
  // stages not reached yet are not in the list
  if (!target) {
    showError(words.unavailable);
    return;
  }
  topTabs.forEach(tab => tab.classList.toggle('active',
    (topTabStages[tab.dataset.topTab] || []).includes(stage)));
  target.scrollIntoView({block: 'nearest'});
  target.click();
}

// links inside the documentation stay inside the documentation panel
document.getElementById('docs-panel').addEventListener('click', event => {
  const link = event.target.closest('a[href^="#"]');
  if (!link) return;
  const target = document.getElementById(link.getAttribute('href').slice(1));
  if (!target) return;
  event.preventDefault();
  target.scrollIntoView({behavior: 'smooth', block: 'start'});
});

// the short help links of the workspace form point into the documentation
const docLinkAnchors = {workspace: 'step-workspace', raw: 'step-raw',
  instrument: 'step-workspace', protected: 'safety'};
document.querySelectorAll('[data-doc-link]').forEach(link =>
  link.addEventListener('click', () =>
    openDocs(docLinkAnchors[link.dataset.docLink] || 'overview')));
document.getElementById('stage-docs').addEventListener('click', () =>
  openDocs(docsAnchor('step', currentStage)));

form.addEventListener('input', () => {
  generation += 1;
  scanForm.reset();
  configurationData = null;
  configurationSetupPending = false;
  detectorSetupPending = false;
  headerIndexCards = [];
  selectedHeaderNames = [];
  selectedHeaderModes = {};
  availableDprtypes = [];
  document.getElementById('header-index').replaceChildren();
  document.getElementById('header-selection').hidden = true;
  document.getElementById('cards').value = '';
  clearResults();
  if (opened || pending) {
    opened = null;
    pending = false;
    currentStage = null;
    scanButton.disabled = true;
    document.getElementById('workspace-state').textContent = words.changed;
    showStages([]);
  }
});

form.addEventListener('submit', async event => {
  event.preventDefault();
  const action = event.submitter.value;
  const data = inputs();
  const attempt = ++generation;
  opened = null;
  pending = true;
  currentStage = null;
  configurationData = null;
  headerIndexCards = [];
  selectedHeaderNames = [];
  selectedHeaderModes = {};
  availableDprtypes = [];
  document.getElementById('header-index').replaceChildren();
  document.getElementById('header-selection').hidden = true;
  document.getElementById('cards').value = '';
  scanButton.disabled = true;
  showStages([]);
  clearResults();
  message.textContent = '';
  document.getElementById('workspace-state').textContent = words.busy;
  try {
    const result = await post('/api/' + action, data);
    if (attempt !== generation) {
      return;
    }
    pending = false;
    if (JSON.stringify(inputs()) !== JSON.stringify(data)) {
      document.getElementById('workspace-state').textContent = words.changed;
      return;
    }
    showOpenedWorkspace(result);
  } catch (error) {
    if (attempt !== generation) return;
    pending = false;
    document.getElementById('workspace-state').textContent = '';
    if (action === 'create' && error.data?.code === 'existing-workspace') {
      chooseExistingWorkspace(error.data, data);
      return;
    }
    message.textContent = showError(error.message || words.failure);
  }
});

function currentDraft() {
  const rows = document.querySelectorAll('#observations tr');
  const classifications = rows.length ? {} : {
    ...(opened?.uiDraft?.classifications || {})};
  for (const row of rows) {
    const select = row.querySelector('.file-type-select');
    if (!select) continue;
    let value = select.value;
    if (value === '__NEW__') {
      value = row.querySelector('.new-dprtype-name').value.trim().toUpperCase();
    }
    const paths = JSON.parse(row.dataset.paths || '[]');
    paths.forEach(path => { classifications[path] = value; });
  }
  // a part of the page that is not shown keeps its saved draft: the
  //   configuration review is only drawn on its own stage
  const previous = opened?.uiDraft || {};
  const reviewShown = Boolean(document.querySelector(
    '#configuration-groups details'));
  const stageSettings = {...(previous.stage_settings || {})};
  const settings = document.getElementById('detector-settings');
  if (settings.children.length && staticStages.has(settings.dataset.stage)) {
    stageSettings[settings.dataset.stage] =
      settings.dataset.stage === 'detector_static' ? detectorOptions()
        : waveOptions();
  }
  return {
    current_stage: currentStage,
    selected_headers: selectedHeaderNames.slice(),
    header_modes: {...selectedHeaderModes},
    classifications,
    cards: selectedCards(),
    configuration_items: reviewShown ? configurationItems() :
      previous.configuration_items || {},
    stage_settings: stageSettings,
    stage_parameter_edits: stageParameterEdits(previous),
    stage_step_includes: stageStepIncludes(previous)
  };
}

function showDraftState(state) {
  // the top-bar autosave status: saving, saved (time) or not saved
  const element = document.getElementById('draft-state');
  element.classList.toggle('is-saved', state === 'saved');
  element.classList.toggle('is-failed', state === 'failed');
  element.textContent = state === 'saving' ? words.draftSaving :
    state === 'saved' ? words.draftSaved.replace('{0}',
      new Date().toLocaleTimeString()) :
    state === 'failed' ? words.draftFailed : '';
}

function restoreDraft(state) {
  suppressDraftSave = true;
  if (Array.isArray(state.selected_headers)) {
    selectedHeaderNames = state.selected_headers.filter(name =>
      typeof name === 'string');
  }
  if (state.header_modes && typeof state.header_modes === 'object') {
    selectedHeaderModes = {...state.header_modes};
  }
  if (typeof state.current_stage === 'string') {
    const step = visibleSteps.find(item => item.id === state.current_stage);
    if (step) selectStage(step);
  }
  renderSelectedHeaders();
  suppressDraftSave = false;
}

function applyDraftClassifications() {
  const state = opened && opened.uiDraft;
  if (!state || !state.classifications) return;
  for (const row of document.querySelectorAll('#observations tr')) {
    const paths = JSON.parse(row.dataset.paths || '[]');
    const values = paths.map(path => state.classifications[path])
      .filter(Boolean);
    if (!values.length) continue;
    const select = row.querySelector('.file-type-select');
    if (availableDprtypes.includes(values[0]) || values[0] === 'IGNORE') {
      select.value = values[0];
    } else if (values[0]) {
      select.value = '__NEW__';
      select.dispatchEvent(new Event('change', {bubbles: true}));
      row.querySelector('.new-dprtype-name').value = values[0];
    }
  }
}

async function saveDraftNow(retry = true) {
  if (!opened || suppressDraftSave) return true;
  clearTimeout(draftTimer);
  try {
    if (draftSavePromise) await draftSavePromise;
    const state = currentDraft();
    showDraftState('saving');
    draftSavePromise = post('/api/draft', {...inputs(),
      workspace_id: opened.workspace_id, revision: opened.revision, state});
    const result = await draftSavePromise;
    opened = {...opened, revision: result.revision, uiDraft: state};
    showDraftState('saved');
    return true;
  } catch (error) {
    draftSavePromise = null;
    // another action (a run, an approval) changed the workspace: take its
    //   revision and save again once (a draft is the latest page state)
    if (error.status === 409 && retry && opened) {
      try {
        const current = await post('/api/open', inputs());
        if (current.workspace_id === opened.workspace_id) {
          opened = {...opened, revision: current.revision};
          return await saveDraftNow(false);
        }
      } catch (ignored) { /* reported below */ }
    }
    showDraftState('failed');
    if (error.status === 409) {
      document.getElementById('workspace-state').textContent = words.changed;
    }
    showError(error.message || words.failure, words.draftNotSaved);
    return false;
  } finally {
    draftSavePromise = null;
  }
}

// save before the page is hidden or closed
document.addEventListener('visibilitychange', () => {
  if (document.visibilityState === 'hidden' && draftTimer) saveDraftNow();
});

function scheduleDraftSave() {
  if (!opened || suppressDraftSave) return;
  clearTimeout(draftTimer);
  draftTimer = setTimeout(() => { draftTimer = null; saveDraftNow(); }, 500);
}

function showResults(result) {
  const table = document.getElementById('observations');
  table.replaceChildren();
  const groups = new Map();
  for (const record of result.records) {
    const signature = identityCards().map(name => [name,
      record.cards.filter(card => card.name.toUpperCase() === name)
        .map(card => Object.hasOwn(card, 'value')
          ? card.value : {unsupported: card.unsupported_type})]);
    const key = JSON.stringify(signature);
    if (!groups.has(key)) groups.set(key, {signature, records: []});
    groups.get(key).records.push(record);
  }
  for (const group of groups.values()) {
    const row = table.insertRow();
    row.dataset.paths = JSON.stringify(group.records.map(record => record.path));
    const paths = group.records.map(record => record.path);
    const files = document.createElement('div');
    files.className = 'observed-values';
    const summary = document.createElement('strong');
    summary.textContent = words.identityFiles.replace('{0}', paths.length);
    files.append(summary);
    const list = document.createElement('span');
    list.textContent = paths.join(', ');
    files.append(list);
    row.insertCell().append(files);
    const values = document.createElement('div');
    values.className = 'observed-values';
    for (const name of selectedCards()) {
      const line = document.createElement('span');
      const shown = [...new Set(group.records.flatMap(record =>
        record.cards.filter(card => card.name.toUpperCase() === name)
          .map(card => Object.hasOwn(card, 'value') ? String(card.value)
            : card.unsupported_type)))];
      line.textContent = `${name}: ${shown.length ? shown.join(', ')
        : words.missingHeader}`;
      values.append(line);
    }
    row.insertCell().append(values);
    const cell = row.insertCell();
    const select = document.createElement('select');
    select.className = 'file-type-select';
    select.setAttribute('aria-label', words.identityFiles.replace('{0}', paths.length));
    const choices = [['', words.chooseType], ['IGNORE', words.ignoreFile],
      ['__NEW__', words.newFileType],
      ...availableDprtypes.map(value => [value, value])];
    for (const [choice, label] of choices) {
      const option = document.createElement('option');
      option.value = choice;
      option.textContent = label;
      select.append(option);
    }
    const newName = document.createElement('input');
    newName.type = 'text';
    newName.className = 'new-dprtype-name';
    newName.placeholder = words.newDprtype;
    newName.hidden = true;
    select.addEventListener('change', () => {
      newName.hidden = select.value !== '__NEW__';
      if (!newName.hidden) newName.focus();
      scheduleDraftSave();
    });
    newName.addEventListener('input', scheduleDraftSave);
    cell.append(select, newName);
  }
  document.getElementById('raw-classification').hidden =
    !table.rows.length && !result.errors.length && !result.truncations.length;
  document.getElementById('empty').hidden = table.rows.length > 0;
  document.getElementById('approve-raw').disabled = !rawReviewComplete;
  document.getElementById('classification-error').textContent =
    result.errors.length || result.truncations.length ? words.incompleteReview : '';
  const notices = document.getElementById('notices');
  const list = notices.querySelector('dl');
  list.replaceChildren();
  for (const [label, entries] of [[words.links, result.skipped_links],
    [words.errors, result.errors], [words.limits, result.truncations]]) {
    if (!entries.length) continue;
    const heading = document.createElement('dt');
    const details = document.createElement('dd');
    heading.textContent = label;
    details.textContent = entries.map(entry => typeof entry === 'string'
      ? entry : JSON.stringify(entry)).join('\n');
    list.append(heading, details);
  }
  notices.hidden = !list.children.length;
}

function clearResults() {
  rawReviewRevision = null;
  rawReviewComplete = false;
  showResults({records: [], skipped_links: [], errors: [], truncations: []});
}

function recommendedCards() {
  const base = form.elements.namedItem('base').value;
  if (base === 'SPIROU') {
    return ['OBSTYPE', 'SBCCAS_P', 'SBCREF_P', 'SBCALI_P', 'OBJECT'];
  }
  return ['ESO DPR TYPE', 'ESO DPR CATG', 'OBJECT'];
}

function selectedCards() {
  return selectedHeaderNames.slice();
}

function identityCards() {
  return selectedHeaderNames.filter(name =>
    selectedHeaderModes[name] === 'identity');
}

function renderSelectedHeaders() {
  const holder = document.getElementById('header-index');
  holder.replaceChildren(...selectedHeaderNames.map(name => {
    const item = headerIndexCards.find(card => card.name === name);
    if (!item) return document.createDocumentFragment();
    const row = document.createElement('div');
    row.className = 'selected-header';
    const key = document.createElement('code');
    key.textContent = item.name;
    const mode = document.createElement('select');
    mode.className = 'header-role-select';
    for (const [value, label] of [['identity', words.identityKey],
                                  ['view', words.viewKey]]) {
      const option = document.createElement('option');
      option.value = value;
      option.textContent = label;
      option.selected = selectedHeaderModes[name] === value;
      mode.append(option);
    }
    mode.addEventListener('change', () => {
      selectedHeaderModes[name] = mode.value;
      updateSelectedCards();
    });
    const comment = document.createElement('small');
    comment.textContent = item.comments.join('; ') || words.noComment;
    const example = document.createElement('span');
    example.textContent = item.examples.length
      ? item.examples.map(String).join(' | ') : words.noExample;
    const remove = document.createElement('button');
    remove.type = 'button';
    remove.innerHTML = '&times;';
    remove.title = words.removeHeader.replace('{0}', item.name);
    remove.setAttribute('aria-label', remove.title);
    remove.addEventListener('click', () => {
      selectedHeaderNames = selectedHeaderNames.filter(value => value !== name);
      delete selectedHeaderModes[name];
      updateSelectedCards();
    });
    row.append(key, mode, comment, example, remove);
    return row;
  }));
}

function updateSelectedCards() {
  renderSelectedHeaders();
  clearResults();
  const cards = selectedCards();
  document.getElementById('cards').value = cards.join(',');
  document.getElementById('selected-header-count').textContent =
    words.selected.replace('{0}', cards.length);
  scanButton.disabled = scanSection.hidden || !opened || !cards.length ||
    !identityCards().length;
  scheduleDraftSave();
  if (cards.length && !identityCards().length) {
    document.getElementById('raw-message').textContent = words.requiredIdentity;
  } else {
    document.getElementById('raw-message').textContent = '';
  }
}

function openHeaderPicker(onSelect = null) {
  let page = 0;
  const pageSize = 15;
  const body = `<div class="header-picker-head">
    <input id="header-picker-search" type="search"
      placeholder="${GUI.esc(words.headerSearch)}">
    <span id="header-picker-count" class="muted"></span></div>
    <div id="header-picker-list" class="header-picker-list"></div>
    <div class="header-picker-foot"><span id="header-picker-page"></span>
      <div class="header-picker-pages"><button type="button"
        id="header-picker-prev">${GUI.esc(words.previous)}</button><button
        type="button" id="header-picker-next">${GUI.esc(words.next)}</button>
      </div></div>`;
  GUI.dialog({id: 'header-picker', title: words.addHeader, body,
    wide: true, buttons: [{label: words.done, cls: 'primary'}]});
  const render = () => {
    const query = document.getElementById('header-picker-search').value
      .toLowerCase().trim();
    const matches = headerIndexCards.filter(item => {
      const text = [item.name, ...item.comments, ...item.examples.map(String)]
        .join(' ').toLowerCase();
      return !query || text.includes(query);
    });
    const pages = Math.max(1, Math.ceil(matches.length / pageSize));
    page = Math.min(page, pages - 1);
    const rows = matches.slice(page * pageSize, (page + 1) * pageSize)
      .map(item => {
        const row = document.createElement('div');
        row.className = 'header-picker-row';
        const identity = document.createElement('div');
        const key = document.createElement('code');
        key.textContent = item.name;
        const comment = document.createElement('p');
        comment.textContent = item.comments.join('; ') || words.noComment;
        identity.append(key, comment);
        const example = document.createElement('div');
        example.className = 'header-picker-example';
        example.textContent = item.examples.map(String).join(' | ') ||
          words.noExample;
        const count = document.createElement('small');
        count.className = 'muted';
        count.textContent = words.files.replace('{0}', item.files);
        const add = document.createElement('button');
        add.type = 'button';
        add.textContent = !onSelect && selectedHeaderNames.includes(item.name)
          ? words.added : '+ ' + words.add;
        add.disabled = !onSelect && selectedHeaderNames.includes(item.name);
        add.addEventListener('click', () => {
          if (onSelect) {
            onSelect(item);
            GUI.closeDialog('header-picker');
            return;
          }
          selectedHeaderNames.push(item.name);
          selectedHeaderModes[item.name] = item.name === 'OBJECT'
            ? 'view' : 'identity';
          updateSelectedCards();
          render();
        });
        row.append(identity, count, example, add);
        return row;
      });
    document.getElementById('header-picker-list').replaceChildren(...rows);
    document.getElementById('header-picker-count').textContent =
      words.headerCount.replace('{0}', matches.length);
    document.getElementById('header-picker-page').textContent = words.pageCount
      .replace('{0}', page + 1).replace('{1}', pages);
    document.getElementById('header-picker-prev').disabled = page === 0;
    document.getElementById('header-picker-next').disabled = page + 1 >= pages;
  };
  document.getElementById('header-picker-search').addEventListener('input', () => {
    page = 0;
    render();
  });
  document.getElementById('header-picker-prev').addEventListener('click', () => {
    page -= 1;
    render();
  });
  document.getElementById('header-picker-next').addEventListener('click', () => {
    page += 1;
    render();
  });
  render();
  document.getElementById('header-picker-search').focus();
}

document.getElementById('add-header-key').addEventListener('click',
  () => openHeaderPicker());

document.getElementById('index-headers').addEventListener('click', async () => {
  if (!opened) return;
  const button = document.getElementById('index-headers');
  const rawMessage = document.getElementById('raw-message');
  button.disabled = true;
  rawMessage.textContent = '';
  try {
    const selected = opened;
    const result = await post('/api/header-index', {...inputs(), ...selected});
    if (opened !== selected) return;
    if (result.errors.length || result.truncations.length) {
      const issues = [...result.errors, ...result.truncations];
      rawMessage.textContent = words.incompleteReview + ' ' +
        issues.map(issue => issue.path).join(', ');
    }
    headerIndexCards = result.cards;
    availableDprtypes = result.dprtypes;
    if (!selectedHeaderNames.length) {
      selectedHeaderNames = recommendedCards()
        .filter(name => headerIndexCards.some(item => item.name === name));
      selectedHeaderNames.forEach(name => {
        selectedHeaderModes[name] = name === 'OBJECT' ? 'view' : 'identity';
      });
    } else {
      selectedHeaderNames = selectedHeaderNames.filter(name =>
        headerIndexCards.some(item => item.name === name));
    }
    document.getElementById('header-selection').hidden = false;
    const selectedBase = form.elements.namedItem('base').value.startsWith('NIRPS')
      ? 'NIRPS' : 'SPIROU';
    document.querySelectorAll('[data-instrument-example]').forEach(example =>
      example.classList.toggle('active',
        example.dataset.instrumentExample === selectedBase));
    updateSelectedCards();
    if (currentStage === 'raw' && opened?.uiDraft?.classifications &&
        Object.keys(opened.uiDraft.classifications).length) {
      setTimeout(() => scanForm.requestSubmit(), 0);
    }
  } catch (error) {
    rawMessage.textContent = showError(error.message || words.failure);
  } finally {
    button.disabled = false;
  }
});

document.getElementById('refresh-onboarding').addEventListener('click', async () => {
  await refreshWorkspace();
});

document.getElementById('logs-onboarding').addEventListener('click', () => {
  stageMessage.textContent = 'No task logs are available in this profile-free stage.';
});

document.getElementById('info-onboarding').addEventListener('click', () => {
  stageMessage.textContent = opened
    ? `Workspace ${opened.workspace_id} revision ${opened.revision}`
    : 'No workspace open.';
});

document.getElementById('shutdown-onboarding').addEventListener('click', async () => {
  if (!window.confirm('Shutdown the onboarding GUI?')) return;
  try {
    await post('/api/shutdown', inputs());
  } catch (error) {
    stageMessage.textContent = error.message || words.failure;
  }
});

async function refreshWorkspace() {
  if (!opened) return;
  const result = await post('/api/open', inputs());
  opened = {workspace_id: result.workspace_id, revision: result.revision,
    uiDraft: result.ui_draft || {}};
  showStages(result.steps);
  const selected = result.steps.find(step => step.id === currentStage);
  if (selected) selectStage(selected);
  document.getElementById('workspace-state').textContent =
    `${words.open} - ${words.revision}: ${result.revision}`;
}

function nextStage() {
  const index = visibleSteps.findIndex(step => step.id === currentStage);
  if (index < 0 || index + 1 >= visibleSteps.length) return;
  selectStage(visibleSteps[index + 1]);
}

document.getElementById('next-stage').addEventListener('click', nextStage);
document.getElementById('next-raw').addEventListener('click', nextStage);
['edit-raw', 'edit-scaffold'].forEach(id => {
  document.getElementById(id).addEventListener('click', () =>
    document.getElementById('edit-stage').click());
});

document.getElementById('edit-stage').addEventListener('click', async () => {
  if (!opened || !currentStage) return;
  if (currentStage === 'workspace') {
    form.querySelector('[name="instrument"]').focus();
    return;
  }
  if (!window.confirm(words.editStageConfirm)) return;
  try {
    if (!await saveDraftNow()) return;
    await post('/api/transition', {...inputs(), revision: opened.revision,
      stage: currentStage, status: 'pending', decision: {}});
    await refreshWorkspace();
  } catch (error) {
    stageMessage.textContent = showError(error.message || words.failure);
  }
});

function rawError(message) {
  document.getElementById('classification-error').textContent =
    showError(message);
}

document.getElementById('approve-raw').addEventListener('click', async () => {
  if (!opened || currentStage !== 'raw' || rawReviewRevision === null) return;
  const classifications = {};
  const newTypes = [];
  const usedTypes = new Set();
  document.getElementById('classification-error').textContent = '';
  for (const row of document.querySelectorAll('#observations tr')) {
    const select = row.querySelector('.file-type-select');
    let dprtype = select.value;
    if (dprtype === '__NEW__') {
      dprtype = row.querySelector('.new-dprtype-name').value.trim()
        .toUpperCase();
      if (!dprtype) {
        rawError(words.newDprtype);
        return;
      }
      newTypes.push(dprtype);
    }
    if (!dprtype) {
      rawError(words.classify);
      return;
    }
    if (dprtype !== 'IGNORE' && usedTypes.has(dprtype)) {
      rawError(words.duplicateDprtype);
      return;
    }
    if (dprtype !== 'IGNORE') usedTypes.add(dprtype);
    for (const path of JSON.parse(row.dataset.paths)) {
      classifications[path] = dprtype;
    }
  }
  const cards = selectedCards();
  const identity = identityCards();
  if (!identity.length) {
    rawError(words.requiredIdentity);
    return;
  }
  if (!Object.keys(classifications).length || !cards.length) return;
  const types = new Set(Object.values(classifications).filter(
    value => value !== 'IGNORE'));
  const missing = [];
  for (const required of ['DARK_FLAT', 'FLAT_DARK', 'FLAT_FLAT']) {
    if (!types.has(required)) missing.push(required);
  }
  const hasDark = ['DARK_DARK', 'DARK_DARK_INT', 'DARK_DARK_TEL']
    .some(value => types.has(value));
  if (!hasDark) missing.push('DARK_DARK (SPIRou: INT and/or TEL)');
  const lampSets = [['FP_FP', 'HCONE_HCONE'], ['FP_FP', 'HCTWO_HCTWO'],
    ['FP_HCONE', 'HCONE_FP'], ['FP_HCTWO', 'HCTWO_FP']];
  const hasLamps = lampSets.some(pair => pair.every(value => types.has(value)));
  if (!hasLamps) missing.push('paired FP and HC exposure');
  if (missing.length) {
    rawError(words.missingIdentities.replace('{0}', missing.join(', ')));
    return;
  }
  try {
    if (!await saveDraftNow()) return;
    const decision = {approved: true, classifications,
      new_types: [...new Set(newTypes)]};
    await post('/api/transition', {...inputs(),
      revision: opened.revision, stage: 'raw', status: 'completed',
      decision});
    await refreshWorkspace();
    nextStage();
  } catch (error) {
    document.getElementById('classification-error').textContent =
      showError(error.message || words.reviewFailed);
  }
});

function renderScaffoldPreview(result, confirm = true) {
  const preview = document.getElementById('scaffold-preview');
  const title = document.createElement('h3');
  title.textContent = `${result.base_instrument} -> ${result.instrument}`;
  const directory = document.createElement('code');
  directory.textContent = result.directory;
  const list = document.createElement('ul');
  result.files.forEach(filename => {
    const row = document.createElement('li');
    row.textContent = filename;
    list.append(row);
  });
  preview.replaceChildren(title, directory, list);
  preview.hidden = false;
  document.getElementById('confirm-scaffold').hidden = !confirm;
}

document.getElementById('prepare-scaffold')
  .addEventListener('click', async () => {
    if (!opened || currentStage !== 'scaffold') return;
    const button = document.getElementById('prepare-scaffold');
    const status = document.getElementById('scaffold-message');
    button.disabled = true;
    status.textContent = '';
    try {
      if (!await saveDraftNow()) return;
      const prepared = await post('/api/prepare', {...inputs(),
        revision: opened.revision, stage: 'scaffold',
        options: {review_only: true}});
      renderScaffoldPreview(prepared.result);
      status.textContent = words.scaffoldSuccess;
    } catch (error) {
      status.textContent = showError(error.message || words.failure);
      if (error.status === 409) await refreshWorkspace();
    } finally {
      button.disabled = false;
    }
  });

document.getElementById('confirm-scaffold')
  .addEventListener('click', async () => {
    if (!opened || currentStage !== 'scaffold') return;
    const button = document.getElementById('confirm-scaffold');
    button.disabled = true;
    try {
      if (!await saveDraftNow()) return;
      const prepared = await post('/api/prepare', {...inputs(),
        revision: opened.revision, stage: 'scaffold',
        options: {confirm: true}});
      stageMessage.textContent = prepared.result.files.map(
        filename => `Created ${filename}`).join('\n');
      await refreshWorkspace();
      document.getElementById('next-scaffold').hidden = false;
    } catch (error) {
      showError(error.message || words.failure);
    } finally {
      button.disabled = false;
    }
  });

document.getElementById('next-scaffold')
  .addEventListener('click', nextStage);

document.getElementById('prepare-configuration')
  .addEventListener('click', async () => {
    if (!opened || currentStage !== 'configuration' ||
        configurationSetupPending) return;
    configurationSetupPending = true;
    const button = document.getElementById('prepare-configuration');
    const status = document.getElementById('configuration-message');
    const loading = document.getElementById('configuration-loading');
    loading.hidden = false;
    loading.setAttribute('aria-busy', 'true');
    document.getElementById('next-configuration').hidden = true;
    button.disabled = true;
    status.textContent = '';
    try {
      if (!await saveDraftNow()) return;
      const prepared = await post('/api/prepare', {...inputs(),
        revision: opened.revision, stage: 'configuration', options: {}});
      configurationData = prepared.result;
      opened = {...opened, revision: prepared.revision};
      const headers = await post('/api/header-index', {...inputs(), ...opened});
      headerIndexCards = headers.cards || [];
      availableDprtypes = headers.dprtypes || [];
      showConfigurationReview(configurationData);
      document.getElementById('workspace-state').textContent =
        `${words.open} - ${words.revision}: ${opened.revision}`;
    } catch (error) {
      status.textContent = showError(error.message || words.failure);
      if (error.data?.error === words.configStale) {
        await refreshWorkspace();
      }
    } finally {
      configurationSetupPending = false;
      loading.hidden = true;
      loading.setAttribute('aria-busy', 'false');
      button.disabled = false;
      if (currentStage === 'configuration') {
        const step = visibleSteps.find(item => item.id === 'configuration');
        document.getElementById('next-configuration').hidden =
          !configurationData || !['completed', 'skipped'].includes(step?.status);
        if (!configurationData) button.hidden = false;
      }
    }
  });

document.getElementById('approve-configuration')
  .addEventListener('click', async () => {
    if (!opened || currentStage !== 'configuration') return;
    const items = configurationItems();
    const reviewed = Object.keys(items);
    if (reviewed.length !== 5 || Object.values(items).some(group =>
        group.some(item => !item.confirmed))) return;
    const status = document.getElementById('configuration-message');
    try {
      if (!await saveDraftNow()) return;
      await post('/api/transition', {...inputs(), revision: opened.revision,
        stage: 'configuration', status: 'completed',
        decision: {approved: true, reviewed, items}});
      await refreshWorkspace();
      nextStage();
    } catch (error) {
      status.textContent = showError(error.message || words.failure);
    }
  });

document.getElementById('next-configuration')
  .addEventListener('click', nextStage);

function renderDetectorSettings(config) {
  const holder = document.getElementById('detector-settings');
  holder.replaceChildren();
  holder.dataset.stage = 'detector_static';
  const files = document.createElement('section');
  const filesTitle = document.createElement('h3');
  filesTitle.textContent = words.configFiles;
  files.append(filesTitle);
  const requirement = document.createElement('p');
  requirement.textContent = words.detectorRequirements;
  files.append(requirement);
  ['raw_dark_files', 'raw_led_files', 'engineering_flat'].forEach(key => {
    const label = document.createElement('label');
    label.className = 'detector-setting';
    const title = document.createElement('span');
    title.textContent = key;
    const input = document.createElement(key === 'engineering_flat' ? 'input' : 'div');
    input.dataset.detectorField = `files.${key}`;
    const value = config.files?.[key];
    if (key !== 'engineering_flat') {
      input.className = 'detector-file-list';
      input.readValue = () => [...input.querySelectorAll('input:checked')]
        .map(check => check.value);
      (config.candidates?.[key] || []).forEach(filename => {
        const option = document.createElement('label');
        const check = document.createElement('input'); check.type = 'checkbox';
        check.value = filename; check.checked = (value || []).includes(filename);
        option.append(check, document.createTextNode(filename)); input.append(option);
      });
      if (!input.children.length) {
        const message = document.createElement('p');
        message.className = 'detector-no-files';
        const dprtype = key === 'raw_led_files' ? 'LED_LED' : 'DARK_DARK';
        message.textContent = words.noEligibleDprtype.replace('{0}', dprtype);
        input.append(message);
      }
      const addFiles = document.createElement('button');
      addFiles.type = 'button';
      addFiles.textContent = words.browseRawForFiles;
      addFiles.title = words.detectorRequirements;
      addFiles.addEventListener('click', () => browseDetectorFiles(key, input));
      input.append(addFiles);
    } else { input.value = value || ''; input.type = 'text'; }
    input.addEventListener('change', updateDetectorRun);
    input.addEventListener('input', updateDetectorRun);
    label.append(title, input);
    if (key === 'engineering_flat') {
      const browse = document.createElement('button'); browse.type = 'button';
      browse.textContent = words.browse;
      browse.addEventListener('click', () => browseEngineeringFlat(input));
      const clear = document.createElement('button'); clear.type = 'button';
      clear.textContent = '\u00d7'; clear.title = words.remove;
      clear.addEventListener('click', () => { input.value = ''; updateDetectorRun(); });
      label.classList.add('is-single-line');
      label.append(browse, clear);
    }
    files.append(label);
  });
  const detector = document.createElement('section');
  const detectorTitle = document.createElement('h3');
  detectorTitle.textContent = words.configConstants;
  detector.append(detectorTitle);
  Object.entries(config.detector || {}).forEach(([key, value]) => {
    const label = document.createElement('label');
    label.className = 'detector-setting';
    const info = config.parameter_info?.[key] || {};
    // the hover shows the long description; a click opens the constant in
    // the documentation
    const title = document.createElement('button');
    title.type = 'button'; title.className = 'parameter-name';
    title.textContent = key;
    setDefinitionHelp(title, {...info, name: info.name || key,
      display_name: key}, 'constants');
    if (info.name) {
      title.addEventListener('click', event => {
        event.preventDefault();
        openDocs(docsAnchor('const', info.name));
      });
    }
    const input = document.createElement('input');
    input.type = 'number'; input.step = key === 'flat_bin_size' ? '1' : 'any';
    input.value = value;
    if (info.minimum !== null && info.minimum !== undefined) input.min = info.minimum;
    if (info.maximum !== null && info.maximum !== undefined) input.max = info.maximum;
    input.addEventListener('input', updateDetectorRun);
    input.dataset.detectorField = `detector.${key}`;
    label.append(title, input);
    detector.append(label);
  });
  holder.append(files, detector);
  holder.hidden = false;
  updateDetectorRun();
}

function updateDetectorRun() {
  const files = detectorOptions().files;
  const fields = [...document.querySelectorAll('[data-detector-field]')];
  const valid = fields.every(field => !field.checkValidity || field.checkValidity());
  runStageButton.disabled = !valid || !(files.raw_dark_files?.length &&
    (files.raw_led_files?.length >= 3 || files.engineering_flat));
  renderWalkthrough();
}

function browseEngineeringFlat(target) {
  openDirectoryPicker(inputs().raw, filename => {
    target.value = filename;
    target.dispatchEvent(new Event('input', {bubbles: true}));
  }, true);
}

function browseDetectorFiles(key, selector) {
  openDirectoryPicker(inputs().raw, async directory => {
    try {
      const result = await post('/api/input-files', {...inputs(), path: directory});
      const expected = key === 'raw_led_files'
        ? new Set(['LED_LED'])
        : new Set(['DARK_DARK', 'DARK_DARK_INT', 'DARK_DARK_TEL']);
      const files = result.files.filter(file => expected.has(file.dprtype));
      if (!files.length) {
        const message = words.noEligibleDprtype.replace(
          '{0}', [...expected].join(', '));
        document.getElementById('stage-message').textContent =
          `${message} ${words.addRawFilesThenReview}`;
        return;
      }
      const holder = document.createElement('div');
      holder.className = 'detector-file-picker';
      files.forEach(file => {
        const button = document.createElement('button'); button.type = 'button';
        button.dataset.file = file.relative;
        button.dataset.selected = 'false';
        button.textContent = `${file.name}  ${file.dprtype}`;
        button.addEventListener('click', () => {
          const selected = button.dataset.selected !== 'true';
          button.dataset.selected = String(selected);
          button.classList.toggle('selected', selected);
        });
        holder.append(button);
      });
      GUI.dialog({id: 'detector-file-picker', title: words.browseRawForFiles,
        body: holder, wide: true, buttons: [
          {label: words.cancel, onclick: close => close()},
          {label: words.add, cls: 'primary', onclick: close => {
            const selected = [...holder.querySelectorAll(
              '[data-selected="true"]')];
            selected.forEach(button => {
              if ([...selector.querySelectorAll('input[type="checkbox"]')]
                  .some(input => input.value === button.dataset.file)) return;
              const label = document.createElement('label');
              const check = document.createElement('input');
              check.type = 'checkbox'; check.value = button.dataset.file;
              check.checked = true;
              check.addEventListener('change', updateDetectorRun);
              label.append(check, document.createTextNode(button.textContent));
              const addButton = selector.querySelector('button');
              selector.insertBefore(label, addButton);
            });
            updateDetectorRun(); close();
          }}
        ]});
    } catch (error) { showError(error.message); }
  });
}

function detectorOptions() {
  const result = {files: {}, detector: {}};
  document.querySelectorAll('[data-detector-field]').forEach(input => {
    const [group, key] = input.dataset.detectorField.split('.');
    if (group === 'files') {
      result.files[key] = key === 'engineering_flat'
        ? input.value.trim() || null
        : input.readValue();
    } else {
      result.detector[key] = Number(input.value);
    }
  });
  return result;
}

function updateStaticRun() {
  if (currentStage === 'detector_static') updateDetectorRun();
  else updateWaveRun();
}

function staticSettingChanged(event) {
  // every change of a stage setting is saved in the draft
  if (event.target.closest('#detector-settings')) scheduleDraftSave();
}
document.getElementById('detector-settings').addEventListener('input',
  staticSettingChanged);
document.getElementById('detector-settings').addEventListener('change',
  staticSettingChanged);

function waveSetting(title, help, input) {
  const label = document.createElement('label');
  label.className = 'detector-setting';
  const name = document.createElement('span');
  name.textContent = title;
  if (help) { name.dataset.helpKey = title; name.dataset.help = help; }
  input.addEventListener('input', updateWaveRun);
  input.addEventListener('change', updateWaveRun);
  label.append(name, input);
  return label;
}

function waveSelect(field, choices, value) {
  const select = document.createElement('select');
  select.dataset.waveField = field;
  choices.forEach(choice => {
    const option = document.createElement('option');
    option.value = choice; option.textContent = choice;
    select.append(option);
  });
  if (choices.includes(value)) select.value = value;
  return select;
}

function waveText(field, value, placeholder = '') {
  const input = document.createElement('input');
  input.type = 'text'; input.dataset.waveField = field;
  input.value = value; input.placeholder = placeholder;
  return input;
}

function renderWaveSettings(config) {
  const holder = document.getElementById('detector-settings');
  holder.replaceChildren();
  holder.dataset.stage = 'static_wave';
  const wave = config.wavelength || {};
  const candidates = config.candidates || {};
  const fibers = candidates.fibers || [];
  // lamps and fibers
  const files = document.createElement('section');
  const filesTitle = document.createElement('h3');
  filesTitle.textContent = words.configFiles;
  const requirement = document.createElement('p');
  requirement.textContent = words.waveRequirements;
  files.append(filesTitle, requirement);
  ['raw_hc_file', 'raw_fp_file'].forEach(key => {
    files.append(waveSetting(key, '', waveSelect(`files.${key}`,
      candidates[key] || [], config.files?.[key])));
  });
  files.append(waveSetting(words.waveReference, '',
    waveSelect('wavelength.wave_fiber', fibers, wave.wave_fiber)));
  const fiberList = document.createElement('div');
  fiberList.className = 'detector-file-list';
  fiberList.dataset.waveField = 'wavelength.fibers';
  fiberList.readValue = () => [...fiberList.querySelectorAll('input:checked')]
    .map(check => check.value);
  fibers.forEach(fiber => {
    const option = document.createElement('label');
    const check = document.createElement('input'); check.type = 'checkbox';
    check.value = fiber; check.checked = (wave.fibers || []).includes(fiber);
    option.append(check, document.createTextNode(fiber));
    fiberList.append(option);
  });
  files.append(waveSetting(words.waveFibers, '', fiberList));
  const independent = document.createElement('input');
  independent.type = 'checkbox'; independent.checked = Boolean(wave.independent);
  independent.dataset.waveField = 'wavelength.independent';
  files.append(waveSetting(words.waveIndependent, '', independent));
  // solver settings (help from the static yaml comments)
  const solver = document.createElement('section');
  const solverTitle = document.createElement('h3');
  solverTitle.textContent = words.waveSettings;
  solver.append(solverTitle);
  Object.entries(wave.coarse || {}).forEach(([key, value]) => {
    const help = config.parameter_info?.[key]?.description || key;
    let input;
    if (typeof value === 'boolean') {
      input = document.createElement('input'); input.type = 'checkbox';
      input.checked = value;
    } else if (key === 'cavity_mm') {
      input = document.createElement('input'); input.type = 'text';
      input.value = Array.isArray(value) ? value.join(', ') : '';
      input.placeholder = 'min, max';
    } else {
      input = document.createElement('input'); input.type = 'number';
      input.step = Number.isInteger(value) && !['wave_first', 'wave_last',
        'resolution'].includes(key) ? '1' : 'any';
      input.value = value === null ? '' : value;
      // only the resolution may be left empty (null)
      input.required = key !== 'resolution';
    }
    input.dataset.waveField = `coarse.${key}`;
    solver.append(waveSetting(key, help, input));
  });
  // fixes per fiber (after looking at the plots of a run)
  const fixes = document.createElement('section');
  const fixesTitle = document.createElement('h3');
  fixesTitle.textContent = words.waveFixes;
  const fixHelp = document.createElement('p');
  fixHelp.textContent = words.waveFixHelp;
  fixes.append(fixesTitle, fixHelp);
  fibers.forEach(fiber => {
    const current = wave.fixes?.[fiber] || {};
    const group = document.createElement('fieldset');
    group.className = 'wave-fixes';
    const legend = document.createElement('legend');
    legend.textContent = fiber;
    const forced = Object.entries(current.forced_m || {})
      .map(([order, mval]) => `${order}:${mval}`).join(', ');
    const offset = document.createElement('input');
    offset.type = 'number'; offset.step = '1';
    offset.value = current.forced_offset || '';
    offset.dataset.waveField = `fixes.${fiber}.forced_offset`;
    const cavity = document.createElement('input');
    cavity.type = 'number'; cavity.step = 'any'; cavity.min = '0';
    cavity.value = current.cavity_override ?? '';
    cavity.dataset.waveField = `fixes.${fiber}.cavity_override`;
    group.append(legend,
      waveSetting(words.waveExcluded, '', waveText(
        `fixes.${fiber}.excluded`, (current.excluded || []).join(', '),
        '0, 5')),
      waveSetting(words.waveForced, '', waveText(
        `fixes.${fiber}.forced_m`, forced, '12:3456')),
      waveSetting(words.waveOffset, '', offset),
      waveSetting(words.waveCavity, '', cavity));
    fixes.append(group);
  });
  holder.append(files, solver, fixes);
  holder.hidden = false;
  updateWaveRun();
}

function parseIntegers(text) {
  // "0, 5" -> [0, 5]; null when not a list of integers
  const parts = text.split(',').map(part => part.trim()).filter(Boolean);
  if (!parts.every(part => /^\d+$/.test(part))) return null;
  return parts.map(Number);
}

function parseForced(text) {
  // "12:3456, 13:3420" -> {'12': 3456, '13': 3420}; null when invalid
  const result = {};
  const parts = text.split(',').map(part => part.trim()).filter(Boolean);
  for (const part of parts) {
    const match = /^(\d+)\s*:\s*(\d+)$/.exec(part);
    if (!match) return null;
    result[String(Number(match[1]))] = Number(match[2]);
  }
  return result;
}

function waveOptions() {
  const result = {files: {}, wavelength: {coarse: {}, fixes: {}}};
  document.querySelectorAll('[data-wave-field]').forEach(input => {
    const [group, key, field] = input.dataset.waveField.split('.');
    const text = typeof input.value === 'string' ? input.value.trim() : '';
    if (input.setCustomValidity) input.setCustomValidity('');
    let value;
    if (group === 'files') {
      result.files[key] = input.value;
    } else if (group === 'wavelength') {
      if (key === 'fibers') value = input.readValue();
      else if (key === 'independent') value = input.checked;
      else value = input.value;
      result.wavelength[key] = value;
    } else if (group === 'coarse') {
      if (input.type === 'checkbox') value = input.checked;
      else if (key === 'cavity_mm') {
        const parts = text.split(',').map(part => part.trim())
          .filter(Boolean).map(Number);
        value = parts.length ? parts : null;
        if (value && (value.length !== 2 || value.some(Number.isNaN))) {
          input.setCustomValidity(words.changed);
        }
      } else value = text === '' ? null : Number(text);
      result.wavelength.coarse[key] = value;
    } else if (group === 'fixes') {
      const fixes = result.wavelength.fixes[key] ||= {};
      if (field === 'excluded') value = parseIntegers(text);
      else if (field === 'forced_m') value = parseForced(text);
      else if (field === 'forced_offset') value = text === '' ? 0 : Number(text);
      else value = text === '' ? null : Number(text);
      if (value === null && ['excluded', 'forced_m'].includes(field)) {
        input.setCustomValidity(words.changed);
      }
      fixes[field] = value;
    }
  });
  return result;
}

function updateWaveRun() {
  const options = waveOptions();
  const fields = [...document.querySelectorAll('[data-wave-field]')];
  const valid = fields.every(field => !field.checkValidity ||
    field.checkValidity());
  const wave = options.wavelength;
  runStageButton.disabled = !valid || !wave.fibers?.length ||
    !wave.fibers.includes(wave.wave_fiber) ||
    !options.files.raw_hc_file || !options.files.raw_fp_file;
  renderWalkthrough();
}

document.getElementById('prepare-stage').addEventListener('click', async () => {
  if (!opened || !currentStage) return;
  const selectedStage = currentStage;
  const selectedWorkspace = opened.workspace_id;
  if (staticStages.has(selectedStage)) {
    if (detectorSetupPending) return;
    detectorSetupPending = true;
    const stageLoading = document.getElementById('stage-loading');
    stageLoading.hidden = false;
    stageLoading.setAttribute('aria-busy', 'true');
    document.getElementById('prepare-stage').hidden = true;
  }
  stageMessage.textContent = '';
  let options;
  try {
    // a static stage starts from its saved settings (if still valid)
    const saved = opened?.uiDraft?.stage_settings?.[selectedStage];
    options = staticStages.has(selectedStage) && saved
      ? {static_config: saved} : {};
  } catch (error) {
    detectorSetupPending = false;
    stageMessage.textContent = words.changed;
    return;
  }
  if (currentStage === 'raw') {
    const cards = document.getElementById('cards').value.split(',')
      .map(value => value.trim()).filter(Boolean);
    if (!cards.length) {
      stageMessage.textContent = words.cards;
      return;
    }
    options.cards = cards;
  }
  try {
    if (!await saveDraftNow()) return;
    let prepared;
    try {
      prepared = await post('/api/prepare', {
        ...inputs(), revision: opened.revision, stage: currentStage, options});
    } catch (error) {
      // saved settings that no longer apply: start from the defaults
      if (!options.static_config) throw error;
      prepared = await post('/api/prepare', {
        ...inputs(), revision: opened.revision, stage: currentStage,
        options: {}});
    }
    if (!opened || opened.workspace_id !== selectedWorkspace ||
      currentStage !== selectedStage) return;
    if (Number.isInteger(prepared.revision)) opened.revision = prepared.revision;
    if (staticStages.has(currentStage)) {
      if (currentStage === 'detector_static') {
        renderDetectorSettings(prepared.result.static_config);
      } else {
        renderWaveSettings(prepared.result.static_config);
      }
      loadStageSteps();
      stageMessage.textContent = prepared.result.command ||
        prepared.result.display;
    } else if (currentStage === 'configuration') {
      const discovered = prepared.result;
      const counts = [discovered.recipes.length,
        discovered.sequences.ref_seq.length,
        discovered.sequences.calib_seq.length, discovered.constants.length,
        discovered.keywords.length];
      stageMessage.textContent = counts.reduce((text, count, index) =>
        text.replace(`{${index}}`, count), words.discoverySummary);
    }
    await refreshWorkspace();
  } catch (error) {
    stageMessage.textContent = showError(error.message || words.failure,
                                         words.errorTitle);
  } finally {
    if (staticStages.has(selectedStage)) {
      detectorSetupPending = false;
      if (currentStage === selectedStage) {
        const stageLoading = document.getElementById('stage-loading');
        stageLoading.hidden = true;
        stageLoading.setAttribute('aria-busy', 'false');
        if (!document.getElementById('detector-settings').children.length) {
          document.getElementById('prepare-stage').hidden = false;
        }
      }
    }
  }
});

function stepStatusText() {
  return {pending: words.stepPending, running: words.stepRunning,
    complete: words.stepComplete, failed: words.stepFailed,
    restored: words.stepRestored, skipped: words.stepSkipped,
    unknown: words.stepUnknown};
}

function fillSelect(select, choices) {
  // keep the user's choice when it is still offered
  const previous = select.value;
  select.replaceChildren(...choices.map(([value, label]) => {
    const option = document.createElement('option');
    option.value = value; option.textContent = label;
    return option;
  }));
  if (choices.some(([value]) => value === previous)) select.value = previous;
}

function renderCheckpointChoices(steps, checkpoints) {
  const controls = document.getElementById('checkpoint-controls');
  controls.hidden = !steps.length || !staticStages.has(currentStage);
  document.getElementById('checkpoint-details').hidden = controls.hidden;
  stageSteps = {steps, checkpoints};
  renderWalkthrough();
  if (!steps.length) return;
  const labels = Object.fromEntries(steps.map(step => [step.key, step.label]));
  fillSelect(document.getElementById('checkpoint-resume'),
    [['', words.resumeBeginning]].concat(checkpoints
      .filter(item => labels[item.step])
      .map(item => [item.id, words.checkpointOption
        .replace('{0}', labels[item.step]).replace('{1}', item.attempt)])));
  fillSelect(document.getElementById('checkpoint-stop'),
    [['', words.stopEnd]].concat(steps.map(step => [step.key, step.label])));
}

function checkpointControls() {
  if (document.getElementById('checkpoint-controls').hidden) return null;
  return {resume: document.getElementById('checkpoint-resume').value || null,
    stop: document.getElementById('checkpoint-stop').value || null};
}

function nextStepPlan() {
  // the step after the furthest checkpoint of the latest attempt that saved
  //   one (each checkpoint holds the whole state up to its step)
  const {steps, checkpoints} = stageSteps;
  if (!steps.length) return null;
  const keys = steps.map(step => step.key);
  const latest = checkpoints.find(item => keys.includes(item.step))?.attempt;
  let index = -1;
  let resume = null;
  checkpoints.filter(item => item.attempt === latest).forEach(item => {
    const position = keys.indexOf(item.step);
    if (position > index) { index = position; resume = item.id; }
  });
  return {resume, next: steps[index + 1] || null, started: index >= 0};
}

function renderWalkthrough() {
  // walk the user through the steps of a checkpointed stage
  const panel = document.getElementById('stage-walkthrough');
  const plan = staticStages.has(currentStage) ? nextStepPlan() : null;
  panel.hidden = !plan ||
    !document.getElementById('detector-settings').children.length;
  runStageButton.hidden = !panel.hidden ||
    !executionStages.has(currentStage) || parameterStages.has(currentStage);
  renderProcessingSteps();
  if (panel.hidden) return;
  const blocked = runStageButton.disabled || stageRunning;
  const next = document.getElementById('run-next-step');
  const remaining = document.getElementById('run-remaining-steps');
  const restart = document.getElementById('restart-steps');
  next.hidden = !plan.next; remaining.hidden = !plan.next;
  next.textContent = plan.next ? words.runStep.replace('{0}', plan.next.label)
    : '';
  next.disabled = blocked; remaining.disabled = blocked;
  restart.hidden = !plan.started; restart.disabled = blocked;
  document.getElementById('walkthrough-status').textContent = plan.next
    ? words.nextStep.replace('{0}', plan.next.label) : words.allStepsRun;
  // the setup is done once a step has run
  if (plan.started && !setupOpenedByUser) {
    document.getElementById('stage-setup').open = false;
  }
}

function stagePlotsFor(node, result) {
  // plots of one step: recorded inside it, or drawn by its function
  return (result.plot_entries || []).filter(plot => {
    const path = plot.step?.path || [];
    const inside = node.path.length > 1 && path.length >= node.path.length &&
      node.path.every((part, index) => path[index] === part);
    return inside || (node.func && plot.func === node.func);
  });
}

function bindPlotViewer() {
  // the shared viewer's markup uses inline onclick handlers, which this
  //   page's content security policy blocks: bind its controls here
  const box = document.getElementById('lightbox');
  if (!box || box.dataset.bound) return;
  box.dataset.bound = '1';
  box.querySelectorAll('[onclick]').forEach(element => {
    const action = element.getAttribute('onclick');
    element.removeAttribute('onclick');
    const handlers = {'GUI.lbClose()': () => GUI.lbClose(),
      'GUI.lbZoom()': () => GUI.lbZoom(),
      'GUI.lbStep(-1)': () => GUI.lbStep(-1),
      'GUI.lbStep(1)': () => GUI.lbStep(1)};
    if (handlers[action]) element.addEventListener('click', handlers[action]);
  });
  // a data: link only downloads with a file name (no navigation to it)
  const showItem = GUI.lbShow;
  GUI.lbShow = function () {
    showItem.apply(this, arguments);
    const item = GUI.lb.items[GUI.lb.index];
    const link = document.getElementById('lb-download');
    if (item && link) link.download = item.path || 'plot.png';
  };
}

function openPlotViewer(stage, plots, index) {
  bindPlotViewer();
  // apero_queue's lightbox: the live matplotlib figure (toolbar, zoom,
  //   pan) when its pickle was kept, the png otherwise, with the plot
  //   definition's caption beside it and previous / next between plots
  const items = plots.map(plot => ({
    path: plot.file, name: plot.title || plot.file,
    title: plot.title || plot.file, description: plot.description || '',
    info: plot.name || '', url: '',
    open: plot.interactive ? () => post('/api/stage-figure', {...inputs(),
      stage, filename: plot.file}) : null}));
  const load = item => post('/api/stage-plot', {...inputs(), stage,
    revision: opened.revision, filename: item.path}).then(data => {
    item.url = data.image;
    // the item may already be on show: swap in its png
    if (GUI.lb.items === items && items[GUI.lb.index] === item) {
      document.getElementById('lb-img').src = data.image;
      document.getElementById('lb-download').href = data.image;
    }
  }).catch(() => null);
  return load(items[index]).then(() => {
    GUI.lightbox(items, index);
    items.forEach((item, number) => { if (number !== index) load(item); });
  });
}

function showStepPlots(node, result) {
  // the plots a step drew, in the shared interactive plot viewer
  const plots = stagePlotsFor(node, result);
  if (plots.length) openPlotViewer(currentStage, plots, plots.length - 1);
}

function stepActions(node, result) {
  const actions = [];
  const plots = stagePlotsFor(node, result);
  if (plots.length) {
    const button = document.createElement('button');
    button.type = 'button'; button.className = 'plots-ready';
    button.textContent = words.plotCount.replace('{0}', plots.length);
    button.addEventListener('click', () => showStepPlots(node, result));
    actions.push(button);
  }
  // checkpointed steps can be chosen as start or stop points
  const step = (result.steps || []).find(item => item.label === node.name);
  if (!step || node.path.length > 2) return actions;
  const saved = (result.checkpoints || []).find(item => item.step === step.key);
  const resume = document.createElement('button');
  resume.type = 'button';
  resume.textContent = words.resumeAfter;
  resume.disabled = !saved;
  resume.title = saved ? '' : words.noCheckpoint;
  resume.addEventListener('click', () => {
    document.getElementById('checkpoint-details').open = true;
    document.getElementById('checkpoint-resume').value = saved.id;
  });
  const stop = document.createElement('button');
  stop.type = 'button';
  stop.textContent = words.stopAfter;
  stop.addEventListener('click', () => {
    document.getElementById('checkpoint-details').open = true;
    document.getElementById('checkpoint-stop').value = step.key;
  });
  return actions.concat([resume, stop]);
}

function renderStageSteps(result) {
  lastStageLog = result;
  const roots = GUI.stepTreeNodes(result.tree || []);
  const panel = document.getElementById('stage-steps-panel');
  panel.hidden = !roots.length;
  GUI.renderStepTree(document.getElementById('stage-steps'), roots, {
    open: stepTreeOpen, text: stepStatusText(),
    onToggle: () => { if (lastStageLog) renderStageSteps(lastStageLog); },
    actions: node => stepActions(node, result)});
  // follow the deepest running step
  const running = [...panel.querySelectorAll('tr.running')].pop();
  if (running && !panel.hidden) {
    followRow(document.getElementById('stage-steps-scroll'), running);
  }
}

async function loadStageSteps() {
  // show the steps, saved checkpoints and latest run before a new run
  if (!opened || !staticStages.has(currentStage)) return;
  const stage = currentStage;
  try {
    const result = await post('/api/stage-log', {...inputs(), stage,
      revision: opened.revision});
    if (!opened || currentStage !== stage) return;
    renderCheckpointChoices(result.steps || [], result.checkpoints || []);
    if ((result.tree || []).length) {
      stageConsole.hidden = false;
      renderStageSteps(result);
    }
    // a run still going (started before this page opened): follow it
    if (result.running) {
      stageRunning = true; showStopButton(result); pollStageLog();
    }
  } catch (error) {
    stageMessage.textContent = error.message || words.failure;
  }
}

async function pollStageLog() {
  if (!opened || !currentStage) return;
  const stage = currentStage;
  try {
    const result = await post('/api/stage-log', {...inputs(),
      stage, revision: opened.revision});
    if (!opened || currentStage !== stage) return;
    if (Number.isInteger(result.revision)) opened.revision = result.revision;
    stageConsole.hidden = false;
    // the log box stays at its end while the user has not scrolled it up
    const atEnd = stageLog.scrollHeight - stageLog.scrollTop -
      stageLog.clientHeight < 24;
    stageLog.innerHTML = GUI.ansiLinesHtml(result.lines || []);
    if (atEnd) stageLog.scrollTop = stageLog.scrollHeight;
    stageRunning = Boolean(result.running);
    showStopButton(result);
    renderCheckpointChoices(result.steps || [], result.checkpoints || []);
    if (parameterStages.has(stage) && result.recipe_steps) {
      processingSteps = result.recipe_steps;
      fileSteps = result.file_steps || [];
      renderProcessingSteps();
    }
    renderStageSteps(result);
    // stages with a step tree show their plots inside it
    stagePlots.hidden = staticStages.has(stage) ||
      Boolean((result.tree || []).length);
    if (!stagePlots.hidden) {
      await showStagePlots(result.plots || [], result.plot_entries || []);
    }
    if (result.running) {
      logTimer = setTimeout(pollStageLog, 1000);
    } else if (stopRequested.has(stage) &&
        Object.hasOwn(result, 'returncode')) {
      // the user stopped this run: nothing to approve
      stopRequested.delete(stage);
      stageMessage.textContent = words.runStopped;
      document.getElementById('approve-stage-result').hidden = true;
    } else if (Object.hasOwn(result, 'returncode')) {
      // apero_processing exits with 0 when it fails: the recorded attempt
      //   status (from its progress) decides
      const succeeded = result.returncode === 0 && !result.failed;
      stageMessage.textContent = succeeded
        ? 'Stage command completed. Review plots and approve the result.'
        : (result.returncode === 0 ? words.runFailed
          : `Stage command exited ${result.returncode}.`);
      if (!succeeded) {
        document.getElementById('approve-stage-result').hidden = true;
      } else if (result.partial) {
        stageMessage.textContent = staticStages.has(stage)
          ? words.stepFinished : words.partialRun;
      } else {
        if (staticStages.has(stage)) stageMessage.textContent = words.allStepsRun;
        document.getElementById('approve-stage-result').hidden =
          !(result.outputs?.length && result.runfiles?.length);
      }
    }
  } catch (error) {
    stageMessage.textContent = error.message || words.failure;
  }
}

// the newest plot records of the stage on show (for the plot viewer)
let latestPlotEntries = [];

async function showStagePlots(plots, entries) {
  latestPlotEntries = entries || [];
  for (const filename of plots.slice(-6)) {
    const plotted = await post('/api/stage-plot', {...inputs(),
      stage: currentStage, revision: opened.revision, filename});
    let image = [...stagePlots.querySelectorAll('img')].find(item =>
      item.dataset.plot === filename);
    if (!image) {
      image = document.createElement('img');
      image.addEventListener('click', () => {
        const entries = latestPlotEntries.length ? latestPlotEntries
          : plots.map(file => ({file, title: file}));
        const index = entries.findIndex(plot => plot.file === filename);
        openPlotViewer(currentStage, entries, Math.max(0, index));
      });
      stagePlots.append(image);
    }
    image.dataset.plot = filename; image.src = plotted.image;
    image.alt = filename; image.loading = 'lazy';
  }
}

document.getElementById('approve-stage-result').addEventListener('click', async () => {
  if (!opened || !currentStage) return;
  const stage = currentStage;
  try {
    const latest = await post('/api/stage-log', {...inputs(), stage});
    opened.revision = latest.revision;
    if (latest.running || latest.returncode !== 0 || latest.failed) return;
    await post('/api/transition', {...inputs(), revision: opened.revision,
      stage, status: 'completed', decision: {approved: true,
        outputs: latest.outputs || [], runfiles: latest.runfiles || []}});
    document.getElementById('approve-stage-result').hidden = true;
    await refreshWorkspace();
    nextStage();
  } catch (error) { stageMessage.textContent = error.message || words.failure; }
});


// ---------------------------------------------------------------------------
// processing stages: tunable constants and recipe steps
// ---------------------------------------------------------------------------
async function loadStageParameters() {
  const stage = currentStage;
  try {
    const result = await post('/api/stage-parameters', {...inputs(), stage,
      revision: opened.revision});
    if (!opened || currentStage !== stage) return;
    processingSteps = result.steps || [];
    renderStageParameters(result);
    renderProcessingSteps();
  } catch (error) {
    stageMessage.textContent = error.message || words.failure;
  }
}

function parameterText(value) {
  if (value === null || value === undefined) return 'None';
  return typeof value === 'object' ? JSON.stringify(value) : String(value);
}

function stepLabel(key) {
  const step = processingSteps.find(item => item.key === key);
  return step ? `${step.key} (${step.recipe})` : key;
}

function renderStageParameters(result) {
  const panel = document.getElementById('stage-parameters');
  const holder = document.getElementById('stage-parameter-groups');
  const groups = result.groups || [];
  panel.hidden = !groups.length;
  document.getElementById('stage-parameters-help').textContent =
    words.parametersHelp.replace('{0}', result.base_instrument || '');
  // groups the user opened stay open when the panel is drawn again
  const open = new Set([...holder.querySelectorAll('details[open]')]
    .map(item => item.dataset.group));
  const edits = opened?.uiDraft?.stage_parameter_edits || {};
  holder.replaceChildren();
  for (const group of groups) {
    const section = document.createElement('details');
    section.className = 'parameter-group';
    section.dataset.group = group.group;
    section.open = open.has(group.group);
    const summary = document.createElement('summary');
    const title = document.createElement('strong');
    title.textContent = `${group.title} (${group.group})`;
    const usedBy = document.createElement('span');
    usedBy.className = 'parameter-used-by';
    usedBy.textContent = words.parameterUsedBy.replace('{0}',
      group.steps.map(stepLabel).join(', '));
    const count = document.createElement('span');
    count.className = 'parameter-count';
    summary.append(title, usedBy, count);
    section.append(summary);
    for (const row of group.rows) {
      section.append(parameterRow(row, Object.hasOwn(edits, row.name)
        ? edits[row.name] : row.value));
    }
    holder.append(section);
  }
  updateParameterState();
}

function parameterRow(row, value) {
  const line = document.createElement('div');
  line.className = 'parameter-item';
  line.dataset.name = row.name;
  line.dataset.default = JSON.stringify(row.default ?? null);
  line.dataset.saved = JSON.stringify(row.value ?? null);
  // the name shows the long description on hover and opens the constant in
  //    the Docs tab (the same source as the ARI documentation)
  const name = document.createElement('button');
  name.type = 'button';
  name.className = 'parameter-name';
  name.textContent = row.display_name;
  setDefinitionHelp(name, row, 'constants');
  name.dataset.helpKey = row.name;
  name.addEventListener('click', () => openDocs(docsAnchor('const', row.name)));
  const holder = document.createElement('span');
  holder.className = 'parameter-editor';
  const editor = () => {
    const field = configurationValueEditor({...row}, {value: holder.value});
    field.addEventListener('input', updateParameterState);
    field.addEventListener('change', updateParameterState);
    holder.replaceChildren(field);
  };
  holder.value = value;
  editor();
  const fallback = document.createElement('span');
  fallback.className = 'parameter-default';
  fallback.textContent = words.parameterDefault.replace('{0}',
    parameterText(row.default));
  const reset = document.createElement('button');
  reset.type = 'button';
  reset.textContent = words.parameterReset;
  reset.addEventListener('click', () => {
    holder.value = row.default ?? null;
    editor();
    updateParameterState();
    scheduleDraftSave();
  });
  const description = document.createElement('p');
  description.className = 'parameter-description';
  description.textContent = row.description || '';
  line.append(name, holder, fallback, reset, description);
  return line;
}

function parameterValue(line) {
  const value = configurationEditorValue(line.querySelector('[data-value]'));
  // an empty editor of a constant without a value is still None
  const empty = value === '' || (Array.isArray(value) && !value.length) ||
    (value && typeof value === 'object' && !Object.keys(value).length);
  return empty && line.dataset.default === 'null' ? null : value;
}

function parameterValid(line) {
  // the default is always accepted (some base values are outside the
  //   bounds declared in the default constants)
  const field = line.querySelector('[data-value]');
  if (JSON.stringify(parameterValue(line) ?? null) === line.dataset.default) {
    field.setAttribute('aria-invalid', 'false');
    return true;
  }
  return validateConfigurationField(field);
}

function updateParameterState() {
  // mark changed values, count them per group and apply the filters
  const text = document.getElementById('stage-parameters-filter').value
    .trim().toLowerCase();
  const changedOnly = document.getElementById('stage-parameters-changed')
    .checked;
  let total = 0;
  document.querySelectorAll('#stage-parameter-groups .parameter-group')
    .forEach(section => {
      let changed = 0;
      let shown = 0;
      section.querySelectorAll('.parameter-item').forEach(line => {
        const valid = parameterValid(line);
        const isChanged = JSON.stringify(parameterValue(line) ?? null) !==
          line.dataset.default;
        line.classList.toggle('is-changed', isChanged);
        line.classList.toggle('invalid', !valid);
        if (isChanged) changed += 1;
        const matches = !text || line.dataset.name.toLowerCase()
          .includes(text) || line.textContent.toLowerCase().includes(text);
        line.hidden = !matches || (changedOnly && !isChanged);
        if (!line.hidden) shown += 1;
      });
      total += changed;
      section.querySelector('.parameter-count').textContent = changed
        ? words.parametersChanged.replace('{0}', changed) : '';
      section.hidden = !shown;
      if ((text || changedOnly) && shown) section.open = true;
    });
  document.getElementById('stage-parameters-count').textContent = total
    ? words.parametersChanged.replace('{0}', total) : '';
}

function stageParameterValues() {
  // every value of the stage (unchanged ones keep their default), or null
  //   when one is not valid
  const values = {};
  let valid = true;
  document.querySelectorAll('#stage-parameter-groups .parameter-item')
    .forEach(line => {
      if (!parameterValid(line)) valid = false;
      values[line.dataset.name] = parameterValue(line) ?? null;
    });
  return valid ? values : null;
}

function markParametersSaved() {
  document.querySelectorAll('#stage-parameter-groups .parameter-item')
    .forEach(line => {
      line.dataset.saved = JSON.stringify(parameterValue(line) ?? null);
    });
  scheduleDraftSave();
}

function stageParameterEdits(previous) {
  // unsaved edits (different from the saved value) survive a reload
  const edits = {...(previous.stage_parameter_edits || {})};
  document.querySelectorAll('#stage-parameter-groups .parameter-item')
    .forEach(line => {
      const value = parameterValue(line) ?? null;
      if (JSON.stringify(value) === line.dataset.saved) {
        delete edits[line.dataset.name];
      } else {
        edits[line.dataset.name] = value;
      }
    });
  return edits;
}

function stageStepIncludes(previous) {
  const includes = {...(previous.stage_step_includes || {})};
  const list = document.getElementById('processing-step-list');
  if (list.dataset.stage && list.children.length) {
    includes[list.dataset.stage] = [...list.querySelectorAll(
      'input[data-include-step]:checked')].map(input => input.value);
  }
  return includes;
}

function includedStepKeys() {
  // the steps of the stage: required ones and the optional ones chosen
  const chosen = new Set([...document.querySelectorAll(
    '#processing-step-list input[data-include-step]:checked')]
    .map(input => input.value));
  return processingSteps.filter(step => !step.optional ||
    chosen.has(step.key)).map(step => step.key);
}

async function showFileRun(file, what) {
  // one preprocessed file: its latest plots (plot viewer) or recipe log
  try {
    const result = await post('/api/file-run', {...inputs(),
      stage: 'preprocess', file});
    if (what === 'plots') {
      if (result.plots.length) {
        openPlotViewer('preprocess', result.plots, result.plots.length - 1);
      }
      return;
    }
    showRunLog(words.fileLogTitle.replace('{0}', file), result.log);
  } catch (error) {
    stageMessage.textContent = error.message || words.failure;
  }
}

function showRunLog(title, log, choices) {
  // one recipe log in a dialog, opened at its end (where errors are);
  //   choices = {names, index, pick(index)} when a run wrote several logs
  const lines = log ? log.lines : [];
  let picker = '';
  if (choices && choices.names.length > 1) {
    picker = '<select class="run-log-pick">' + choices.names.map(
      (name, index) => `<option value="${index}"` +
        `${index === choices.index ? ' selected' : ''}>` +
        `${GUI.esc(name)}</option>`).join('') + '</select>';
  }
  const body = log
    ? picker +
      `<p class="muted small file-log-path">${GUI.esc(log.path)}</p>` +
      `<pre class="file-log">${GUI.ansiLinesHtml(lines)}</pre>`
    : `<p>${GUI.esc(words.noFileLog)}</p>`;
  GUI.dialog({id: 'file-log-dialog', wide: true, title, body});
  const pre = document.querySelector('#file-log-dialog pre.file-log');
  if (pre) pre.scrollTop = pre.scrollHeight;
  const select = document.querySelector('#file-log-dialog .run-log-pick');
  if (select) {
    select.addEventListener('change', () =>
      choices.pick(Number(select.value)));
  }
}

async function showStepRun(key, what, index = 0) {
  // one recipe step: the plots of its latest run (plot viewer) or its
  //   recipe logs
  try {
    const result = await post('/api/step-run', {...inputs(),
      stage: currentStage, key, log_index: index});
    if (what === 'plots') {
      if (result.plots.length) {
        openPlotViewer(currentStage, result.plots, result.plots.length - 1);
      }
      return;
    }
    showRunLog(words.fileLogTitle.replace('{0}', stepLabel(key)),
      result.log, {names: result.logs || [], index: result.log_index,
        pick: choice => showStepRun(key, 'log', choice)});
  } catch (error) {
    stageMessage.textContent = error.message || words.failure;
  }
}

function renderFileSteps() {
  // preprocessing: one row per raw file (run one, the rest, or all again)
  const list = document.getElementById('processing-step-list');
  const blocked = stageRunning;
  const text = {...stepStatusText(), stale: words.stepStale,
    queued: words.stepQueued};
  list.dataset.stage = currentStage;
  list.classList.add('is-file-list');
  list.replaceChildren();
  let running = null;
  fileSteps.forEach(step => {
    const item = document.createElement('li');
    item.className = `processing-step is-${step.status}`;
    const title = document.createElement('span');
    title.className = 'processing-step-name';
    title.textContent = step.file;
    if (step.kind) {
      const kind = document.createElement('small');
      kind.className = 'processing-step-kind'; kind.textContent = step.kind;
      title.append(' ', kind);
    }
    const status = document.createElement('span');
    status.className = 'processing-step-status';
    status.textContent = text[step.status] || step.status;
    const actions = document.createElement('span');
    actions.className = 'processing-step-actions';
    const once = document.createElement('button');
    once.type = 'button'; once.textContent = words.runThisFile;
    once.disabled = blocked;
    once.addEventListener('click', () => runStage(null, null, [step.file]));
    // the latest streamed plots and the recipe log of this file
    const plots = document.createElement('button');
    plots.type = 'button'; plots.className = step.plots ? 'plots-ready' : '';
    plots.textContent = words.plotCount.replace('{0}', step.plots || 0);
    plots.disabled = !step.plots;
    plots.addEventListener('click', () => showFileRun(step.file, 'plots'));
    const log = document.createElement('button');
    log.type = 'button'; log.textContent = words.fileLog;
    log.addEventListener('click', () => showFileRun(step.file, 'log'));
    actions.append(once, plots, log);
    item.append(title, status, actions);
    list.append(item);
    if (step.status === 'running') running = item;
  });
  // follow the running file inside the list (not the page), unless the
  //   user scrolled the list in the last few seconds
  if (running) followRow(list, running);
  const done = fileSteps.filter(step => step.status === 'complete').length;
  const remaining = fileSteps.filter(step =>
    ['pending', 'failed'].includes(step.status)).map(step => step.file);
  const next = fileSteps.find(step =>
    ['pending', 'failed', 'stale'].includes(step.status));
  const nextButton = document.getElementById('run-next-recipe');
  nextButton.hidden = !next;
  nextButton.disabled = blocked;
  nextButton.textContent = next ? words.runStep.replace('{0}', next.file) : '';
  nextButton.dataset.key = '';
  nextButton.dataset.file = next ? next.file : '';
  const rest = document.getElementById('run-remaining-files');
  rest.hidden = remaining.length < 2;
  rest.disabled = blocked;
  rest.dataset.files = JSON.stringify(remaining);
  const all = document.getElementById('run-all-recipes');
  all.textContent = words.runAllFiles; all.disabled = blocked;
  document.getElementById('processing-steps-title').textContent =
    words.rawFiles;
  document.getElementById('processing-steps-status').textContent =
    words.filesDone.replace('{0}', done).replace('{1}', fileSteps.length);
}

function renderProcessingSteps() {
  const panel = document.getElementById('processing-steps');
  const list = document.getElementById('processing-step-list');
  panel.hidden = !parameterStages.has(currentStage) ||
    !processingSteps.length;
  if (panel.hidden) return;
  if (currentStage === 'preprocess' && fileSteps.length) {
    renderFileSteps();
    return;
  }
  list.classList.remove('is-file-list');
  document.getElementById('run-remaining-files').hidden = true;
  document.getElementById('run-all-recipes').textContent = words.runAllSteps;
  document.getElementById('processing-steps-title').textContent =
    words.stepsTitle;
  document.getElementById('run-next-recipe').dataset.file = '';
  // keep the optional steps the user chose (or saved in the draft)
  let chosen;
  if (list.dataset.stage === currentStage && list.children.length) {
    chosen = new Set([...list.querySelectorAll(
      'input[data-include-step]:checked')].map(input => input.value));
  } else {
    chosen = new Set((opened?.uiDraft?.stage_step_includes || {})
      [currentStage] || []);
  }
  list.dataset.stage = currentStage;
  const blocked = stageRunning;
  const text = {...stepStatusText(), stale: words.stepStale};
  list.replaceChildren();
  processingSteps.forEach((step, index) => {
    const item = document.createElement('li');
    item.className = `processing-step is-${step.status}`;
    const title = document.createElement('span');
    title.className = 'processing-step-name';
    title.textContent = stepLabel(step.key);
    if (step.optional) {
      const include = document.createElement('label');
      include.className = 'processing-step-include';
      const box = document.createElement('input');
      box.type = 'checkbox'; box.value = step.key;
      box.dataset.includeStep = '1';
      box.checked = chosen.has(step.key);
      box.addEventListener('change', () => {
        renderProcessingSteps(); scheduleDraftSave();
      });
      include.append(box, document.createTextNode(` ${words.optionalStep}`));
      title.append(' ', include);
    }
    const status = document.createElement('span');
    status.className = 'processing-step-status';
    status.textContent = text[step.status] || step.status;
    const actions = document.createElement('span');
    actions.className = 'processing-step-actions';
    const included = !step.optional || chosen.has(step.key);
    const once = document.createElement('button');
    once.type = 'button'; once.textContent = words.runThisStep;
    once.disabled = blocked || !included;
    once.addEventListener('click', () => runStage(null, [step.key]));
    const onward = document.createElement('button');
    onward.type = 'button'; onward.textContent = words.runFromHere;
    onward.disabled = blocked || !included;
    onward.addEventListener('click', () => runStage(null,
      includedStepKeys().filter(key => processingSteps.findIndex(
        other => other.key === key) >= index)));
    // the plots and recipe logs of the step's latest run
    const plots = document.createElement('button');
    plots.type = 'button'; plots.className = step.plots ? 'plots-ready' : '';
    plots.textContent = words.plotCount.replace('{0}', step.plots || 0);
    plots.disabled = !step.plots;
    plots.addEventListener('click', () => showStepRun(step.key, 'plots'));
    const log = document.createElement('button');
    log.type = 'button'; log.textContent = words.fileLog;
    log.disabled = !step.started;
    log.addEventListener('click', () => showStepRun(step.key, 'log'));
    actions.append(once, onward, plots, log);
    item.append(title, status, actions);
    list.append(item);
  });
  const keys = includedStepKeys();
  const next = processingSteps.find(step => keys.includes(step.key) &&
    step.status !== 'complete');
  const nextButton = document.getElementById('run-next-recipe');
  nextButton.hidden = !next;
  nextButton.disabled = blocked;
  nextButton.textContent = next
    ? words.runStep.replace('{0}', stepLabel(next.key)) : '';
  nextButton.dataset.key = next ? next.key : '';
  document.getElementById('run-all-recipes').disabled = blocked ||
    !keys.length;
  document.getElementById('processing-steps-status').textContent = next
    ? words.nextStep.replace('{0}', stepLabel(next.key))
    : words.allStepsRun;
}

document.getElementById('run-next-recipe').addEventListener('click', event => {
  if (event.target.dataset.file) {
    runStage(null, null, [event.target.dataset.file]);
  } else if (event.target.dataset.key) {
    runStage(null, [event.target.dataset.key]);
  }
});
document.getElementById('run-remaining-files').addEventListener('click',
  event => runStage(null, null, JSON.parse(event.target.dataset.files ||
    '[]')));
document.getElementById('run-all-recipes').addEventListener('click', () =>
  runStage(null, includedStepKeys()));
['processing-step-list', 'stage-steps-scroll'].forEach(id => {
  const box = document.getElementById(id);
  box.addEventListener('scroll', () => {
    // a scroll this page made is not the user's
    if (box.dataset.autoScroll) delete box.dataset.autoScroll;
    else userScrolled[id] = Date.now();
  });
});
document.getElementById('stage-parameters-filter').addEventListener('input',
  updateParameterState);
document.getElementById('stage-parameters-changed').addEventListener('change',
  updateParameterState);

// stages whose run the user asked to stop (the next ended poll says so)
const stopRequested = new Set();

function showStopButton(result) {
  // the stop button shows while the stage's job is running
  const box = document.getElementById('stage-running');
  box.hidden = !result.running;
  document.getElementById('stop-stage').disabled =
    stopRequested.has(currentStage);
  document.getElementById('stage-running-text').textContent =
    result.running ? words.stepRunning : '';
}

document.getElementById('stop-stage').addEventListener('click', async () => {
  if (!opened || !currentStage) return;
  const stage = currentStage;
  const button = document.getElementById('stop-stage');
  button.disabled = true;
  try {
    stopRequested.add(stage);
    await post('/api/stop-stage', {...inputs(), stage});
  } catch (error) {
    stopRequested.delete(stage);
    button.disabled = false;
    stageMessage.textContent = error.message || words.failure;
  }
});

async function runStage(controls, runKeys = null, files = null) {
  // controls: checkpoint start/stop (null: the stage's own choice)
  // runKeys: the recipe steps of a processing stage to run (null: all)
  // files: preprocessing only, the raw files to run (null: all)
  if (!opened || !currentStage || !executionStages.has(currentStage)) return;
  let options;
  try {
    options = {include_optional: []};
    if (parameterStages.has(currentStage) && processingSteps.length) {
      const parameters = stageParameterValues();
      if (!parameters) {
        stageMessage.textContent = words.invalidParameters;
        document.getElementById('stage-parameters').open = true;
        return;
      }
      options.parameters = parameters;
      options.run_keys = runKeys || includedStepKeys();
      if (currentStage === 'preprocess' && files?.length) {
        options.files = files;
      }
      options.include_optional = processingSteps.filter(step =>
        step.optional && options.run_keys.includes(step.key))
        .map(step => step.recipe);
    }
    if (staticStages.has(currentStage)) {
      options.static_config = currentStage === 'detector_static'
        ? detectorOptions() : waveOptions();
      if (controls) options.checkpoint = controls;
    }
  } catch (error) {
    stageMessage.textContent = words.changed;
    return;
  }
  // a completed stage goes back to pending before it runs again (later
  //   completed stages become stale until they are reviewed again)
  if (stageComplete() && !await reopenStage()) return;
  runStageButton.disabled = true;
  stageRunning = true; renderWalkthrough();
  stageMessage.textContent = '';
  document.getElementById('approve-stage-result').hidden = true;
  const start = () => post('/api/run-stage', {...inputs(),
    revision: opened.revision, stage: currentStage, options});
  try {
    let result;
    try {
      result = await start();
    } catch (error) {
      // the last run's completion (or an autosave) moved the workspace on
      //   after this page read it: take the current revision, ask once more
      if (error.status !== 409) throw error;
      const current = await post('/api/open', inputs());
      if (current.workspace_id !== opened.workspace_id) throw error;
      opened = {...opened, revision: current.revision};
      result = await start();
    }
    if (Number.isInteger(result.revision)) opened.revision = result.revision;
    if (result.started) {
      if (staticStages.has(currentStage)) {
        document.getElementById('stage-setup').open = false;
      }
      // the values sent are now the saved ones
      markParametersSaved();
      stageMessage.textContent = result.command || result.message;
      await pollStageLog();
    } else {
      stageRunning = false;
      stageMessage.textContent = result.message || words.failure;
    }
  } catch (error) {
    stageRunning = false;
    stageMessage.textContent = error.message || words.failure;
  } finally {
    if (staticStages.has(currentStage)) updateStaticRun();
    else runStageButton.disabled = false;
    renderWalkthrough();
  }
}

function stageComplete() {
  return visibleSteps.some(step => step.id === currentStage &&
    ['completed', 'skipped'].includes(step.status));
}

async function reopenStage() {
  // ask, then mark the current stage pending; true once it is reopened
  if (!window.confirm(words.editStageConfirm)) return false;
  try {
    if (!await saveDraftNow()) return false;
    await post('/api/transition', {...inputs(), revision: opened.revision,
      stage: currentStage, status: 'pending', decision: {}});
    const result = await post('/api/open', inputs());
    opened = {...opened, revision: result.revision,
      uiDraft: result.ui_draft || opened.uiDraft};
    showStages(result.steps);
    document.getElementById('next-stage').hidden = true;
    return true;
  } catch (error) {
    stageMessage.textContent = showError(error.message || words.failure);
    return false;
  }
}

runStageButton.addEventListener('click', () => runStage(checkpointControls()));
document.getElementById('run-next-step').addEventListener('click', () => {
  const plan = nextStepPlan();
  if (plan?.next) runStage({resume: plan.resume, stop: plan.next.key});
});
document.getElementById('run-remaining-steps').addEventListener('click', () => {
  const plan = nextStepPlan();
  if (plan?.next) runStage({resume: plan.resume, stop: null});
});
document.getElementById('restart-steps').addEventListener('click', () => {
  const first = stageSteps.steps[0];
  if (first) runStage({resume: null, stop: first.key});
});
document.getElementById('stage-setup').addEventListener('toggle', event => {
  // a setup the user opened again stays open
  if (event.target.open && stageSteps.checkpoints.length) {
    setupOpenedByUser = true;
  }
});

scanForm.addEventListener('submit', async event => {
  event.preventDefault();
  if (!opened) return;
  const rawMessage = document.getElementById('raw-message');
  const cards = document.getElementById('cards').value.split(',')
    .map(value => value.trim()).filter(Boolean);
  if (!cards.length) {
    rawMessage.textContent = words.cards;
    return;
  }
  rawMessage.textContent = '';
  scanButton.disabled = true;
  clearResults();
  try {
    if (!await saveDraftNow()) return;
    const selected = opened;
    const identity_cards = identityCards();
    if (!identity_cards.length) {
      rawMessage.textContent = words.requiredIdentity;
      return;
    }
    const result = await post('/api/prepare', {...inputs(),
      revision: selected.revision, stage: 'raw',
      options: {cards, identity_cards}});
    if (opened === selected) {
      opened = {...selected, revision: result.result.revision};
      if (JSON.stringify(cards) === JSON.stringify(selectedCards())) {
        rawReviewRevision = result.result.revision;
        const observations = result.result.snapshot.observations;
        rawReviewComplete = !observations.errors.length &&
          !observations.truncations.length && observations.records.length > 0;
        showResults(observations);
        applyDraftClassifications();
      }
    }
  } catch (error) {
    if (opened === selected) {
      rawMessage.textContent = showError(error.message || words.failure);
    }
  } finally {
    scanButton.disabled = scanSection.hidden || !opened ||
      !selectedCards().length || !identityCards().length;
  }
});

showStages([]);