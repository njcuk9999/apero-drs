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
// every stage shows its number of all the stages (e.g. 01/14)
stageItems.forEach(item => {
  item.dataset.total = String(stageItems.size).padStart(2, '0');
});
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
// the recipe step whose recipe steps the step tree shows (null: the latest
//   run of the stage)
let selectedStepKey = null;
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
let stageSteps = {steps: [], checkpoints: [], plots: []};
// static_wave: the per-fiber fixes, the fiber cards of the guided parts and
//    the confirmations ({confirmed: {fiber: checkpoint id}, runFixes:
//    {fiber: fixes the fiber was last solved with}}, kept in the draft)
let waveFixSets = {};
let waveFiberCards = {};
let waveState = null;
let stageRunning = false;
let setupOpenedByUser = false;
const executionStages = new Set(['detector_static', 'preprocess',
  'ref_pre_wave', 'night_pre_wave', 'extract_lamps', 'static_wave',
  'ref_post_wave', 'night_post_wave']);
// apero_static stages: settings form, checkpoints and step actions
const staticStages = new Set(['detector_static', 'static_wave']);
// processing stages run as recipe steps with tunable constants
const parameterStages = new Set(['preprocess', 'ref_pre_wave',
  'night_pre_wave', 'extract_lamps', 'ref_post_wave', 'night_post_wave']);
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
  review: words.reviewPurpose, publish: ''
};
let visibleSteps = [];
let configurationData = null;
let reviewData = null;
let reviewState = null;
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
  stageSteps = {steps: [], checkpoints: [], plots: []};
  document.getElementById('wave-walkthrough').hidden = true;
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
  // the review has its own page (and approval)
  showReviewPanel(step.id === 'review');
  showPublishPanel(step.id === 'publish');
  if (step.id === 'review' || step.id === 'publish') {
    document.getElementById('prepare-stage').hidden = true;
    stagePlots.hidden = true;
  }
  processingSteps = []; fileSteps = []; selectedStepKey = null;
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
  reviewData = null; reviewState = null;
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
  // (a constant link jumps far, to the constants section: no smooth
  //    scrolling, as in openDocs)
  target.scrollIntoView({block: 'start'});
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
  reviewData = null; reviewState = null;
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
  reviewData = null; reviewState = null;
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
    stage_step_includes: stageStepIncludes(previous),
    wave_state: waveState || loadWaveState(previous.wave_state),
    review_state: reviewState || loadReviewState(previous.review_state)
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
  if (!event.target.closest('#detector-settings')) return;
  if (event.target.closest('#wave-parameter-groups')) updateWaveRun();
  scheduleDraftSave();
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

function waveSelect(field, choices, value, label = choice => choice) {
  const select = document.createElement('select');
  select.dataset.waveField = field;
  choices.forEach(choice => {
    const option = document.createElement('option');
    option.value = choice; option.textContent = label(choice);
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
  // a combined extraction (extract_lamps) is named by its exposure count
  const combined = candidates.combined || {};
  const lampLabel = name => Object.hasOwn(combined, name)
    ? words.combinedLamp.replace('{0}', combined[name]).replace('{1}', name)
    : name;
  ['raw_hc_file', 'raw_fp_file'].forEach(key => {
    files.append(waveSetting(key, '', waveSelect(`files.${key}`,
      candidates[key] || [], config.files?.[key], lampLabel)));
  });
  // settings: TOOLS.STATIC.WAVE constants (the same rows as the stage
  //    parameters of the processing stages: description, default, reset)
  const settings = document.createElement('div');
  settings.id = 'wave-parameter-groups';
  const open = new Set([...holder.dataset.openGroups?.split(',') || []]);
  (config.groups || []).forEach((group, index) => {
    const section = document.createElement('details');
    section.className = 'parameter-group';
    section.dataset.group = group.group;
    section.open = open.size ? open.has(group.group) : index === 0;
    section.addEventListener('toggle', () => {
      holder.dataset.openGroups = [...settings.querySelectorAll(
        'details[open]')].map(item => item.dataset.group).join(',');
    });
    const summary = document.createElement('summary');
    const title = document.createElement('strong');
    const groupTitle = {fibers: words.waveGroupFibers,
      range: words.waveGroupRange, solver: words.waveGroupSolver};
    title.textContent = groupTitle[group.group] || group.group;
    const count = document.createElement('span');
    count.className = 'parameter-count';
    summary.append(title, count);
    section.append(summary);
    group.rows.forEach(row => {
      const line = parameterRow(row, row.value);
      line.dataset.waveKey = row.key;
      section.append(line);
    });
    settings.append(section);
  });
  // fixes per fiber: shown with the plot of the fiber in the guided parts
  //    (built here, with the other settings, so they are always read)
  waveFixSets = {};
  fibers.forEach(fiber => {
    const current = wave.fixes?.[fiber] || {};
    const group = document.createElement('details');
    group.className = 'wave-fixes';
    group.open = Object.values(current).some(value => Array.isArray(value)
      ? value.length : (value && typeof value === 'object'
        ? Object.keys(value).length : Boolean(value)));
    const legend = document.createElement('summary');
    legend.textContent = words.waveFiberFixes.replace('{0}', fiber);
    const help = document.createElement('p');
    help.className = 'parameter-description';
    help.textContent = words.waveFixHelp;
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
    group.append(legend, help,
      waveSetting(words.waveExcluded, '', waveText(
        `fixes.${fiber}.excluded`, (current.excluded || []).join(', '),
        '0, 5')),
      waveSetting(words.waveForced, '', waveText(
        `fixes.${fiber}.forced_m`, forced, '12:3456')),
      waveSetting(words.waveOffset, '', offset),
      waveSetting(words.waveCavity, '', cavity));
    waveFixSets[fiber] = group;
  });
  waveState = loadWaveState(opened?.uiDraft?.wave_state);
  buildWaveParts();
  holder.append(files, settings);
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

const waveTopKeys = new Set(['wave_fiber', 'fibers', 'independent',
  'wave_domain', 'wave_approx']);

function waveOptions() {
  const result = {files: {}, wavelength: {coarse: {}, fixes: {}}};
  document.querySelectorAll('#wave-parameter-groups .parameter-item')
    .forEach(line => {
      const key = line.dataset.waveKey;
      const value = parameterValue(line) ?? null;
      if (waveTopKeys.has(key)) result.wavelength[key] = value;
      else result.wavelength.coarse[key] = value;
    });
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

function waveRowValid(line) {
  // the checks the runner makes on these settings (its error otherwise)
  const value = parameterValue(line);
  const pair = item => Array.isArray(item) && item.length === 2 &&
    item.every(part => typeof part === 'number' && part > 0) &&
    item[0] < item[1];
  switch (line.dataset.waveKey) {
    case 'wave_domain': return pair(value);
    case 'cavity_mm': return value === null || pair(value);
    case 'resolution': return value === null || value > 0;
    case 'fibers': return Array.isArray(value) && value.length > 0 &&
      new Set(value).size === value.length;
    default: return value !== null && value !== '';
  }
}

function updateWaveRun() {
  const options = waveOptions();
  const fields = [...document.querySelectorAll('[data-wave-field]')];
  let valid = fields.every(field => !field.checkValidity ||
    field.checkValidity());
  // the settings rows: changed (from the template) and valid
  document.querySelectorAll('#wave-parameter-groups .parameter-group')
    .forEach(section => {
      let changed = 0;
      section.querySelectorAll('.parameter-item').forEach(line => {
        const lineValid = parameterValid(line) && waveRowValid(line);
        const isChanged = JSON.stringify(parameterValue(line) ?? null) !==
          line.dataset.default;
        line.classList.toggle('is-changed', isChanged);
        line.classList.toggle('invalid', !lineValid);
        if (isChanged) changed += 1;
        if (!lineValid) valid = false;
      });
      section.querySelector('.parameter-count').textContent = changed
        ? words.parametersChanged.replace('{0}', changed) : '';
    });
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

function renderCheckpointChoices(steps, checkpoints, plots = []) {
  const controls = document.getElementById('checkpoint-controls');
  controls.hidden = !steps.length || !staticStages.has(currentStage);
  document.getElementById('checkpoint-details').hidden = controls.hidden;
  stageSteps = {steps, checkpoints, plots};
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
  // static_wave: guided parts, each checked before the next (no run of
  //    every step at once)
  const guided = currentStage === 'static_wave' &&
    Boolean(document.getElementById('detector-settings').children.length) &&
    stageSteps.steps.length > 0;
  document.getElementById('wave-walkthrough').hidden = !guided;
  if (guided) {
    panel.hidden = true;
    runStageButton.hidden = true;
    document.getElementById('checkpoint-details').hidden = true;
    renderProcessingSteps();
    updateWaveParts();
    if (Object.keys(waveCurrentCheckpoints()).length && !setupOpenedByUser) {
      document.getElementById('stage-setup').open = false;
    }
    return;
  }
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

// static_wave parts: their steps and the step whose checkpoint they
//    resume from (the reference part always searches the cavity again, so
//    changed search settings never meet an out-of-date checkpoint)
const waveParts = [
  {key: 'prepare', steps: ['hc_catalogue', 'night_reduction'], from: null},
  {key: 'reference', steps: ['ref_cavity', 'ref_solve'],
    from: 'night_reduction'},
  {key: 'others', steps: ['other_fibers'], from: 'ref_solve'},
  {key: 'write', steps: ['plots', 'products', 'update_repo'],
    from: 'other_fibers'}];

function loadWaveState(saved) {
  // the saved confirmations (an older or empty draft has none)
  const plain = value => value && typeof value === 'object' &&
    !Array.isArray(value) ? {...value} : {};
  return {confirmed: plain(saved?.confirmed), runFixes: plain(saved?.runFixes)};
}

// the part shown in the inner tabs (null: the part to act on next)
let waveSelectedPart = null;

function waveCurrentCheckpoints() {
  // the checkpoints of the latest chain: the newest checkpoint of a step
  //   counts only when it is not older than the one of the step before
  const current = {};
  let floor = -1;
  for (const step of stageSteps.steps) {
    const found = stageSteps.checkpoints.find(item => item.step === step.key);
    if (!found || Number(found.attempt) < floor) break;
    current[step.key] = found;
    floor = Number(found.attempt);
  }
  return current;
}

function waveFibers() {
  // the reference fiber and the other fibers of the current settings
  const wave = waveOptions().wavelength;
  const fibers = wave.fibers || [];
  const ref = fibers.includes(wave.wave_fiber) ? wave.wave_fiber : fibers[0];
  return {ref, others: fibers.filter(fiber => fiber !== ref),
    fixes: wave.fixes || {}};
}

function waveFiberPlot(fiber, checkpoint) {
  // the newest summary plot of a fiber made by the run that saved the
  //   checkpoint of the step that solved it (the plot comes just before)
  if (!checkpoint) return null;
  const found = (stageSteps.plots || []).filter(plot =>
    plot.name === 'SUM_STATIC_WAVE' && typeof plot.time === 'number' &&
    (plot.title || '').startsWith(`fiber ${fiber}:`) &&
    plot.time <= checkpoint.created + 1);
  found.sort((first, second) => first.time - second.time);
  return found.at(-1) || null;
}

function waveFixesChanged(fiber, fixes) {
  // the fixes of a fiber differ from those it was last solved with
  const used = waveState?.runFixes?.[fiber];
  return used !== undefined && used !== JSON.stringify(fixes[fiber] || {});
}

function buildWaveParts() {
  const list = document.getElementById('wave-parts');
  document.getElementById('wave-walkthrough-intro').textContent =
    words.waveIntro;
  list.replaceChildren();
  const tabs = document.getElementById('wave-tabs');
  tabs.replaceChildren();
  waveSelectedPart = null;
  const tabTexts = {prepare: words.waveTabPrepare,
    reference: words.waveTabReference, others: words.waveTabOthers,
    write: words.waveTabWrite};
  const texts = {
    prepare: [words.wavePrepareTitle, words.wavePrepareHelp],
    reference: [words.waveRefTitle, words.waveRefHelp],
    others: [words.waveOthersTitle, words.waveOthersHelp],
    write: [words.waveWriteTitle, words.waveWriteHelp]};
  waveParts.forEach(part => {
    const item = document.createElement('li');
    item.className = 'wave-part';
    item.dataset.part = part.key;
    const heading = document.createElement('div');
    heading.className = 'wave-part-heading';
    const title = document.createElement('strong');
    const status = document.createElement('span');
    status.className = 'wave-part-status';
    heading.append(title, status);
    const help = document.createElement('p');
    help.className = 'section-purpose';
    help.textContent = texts[part.key][1];
    const fibers = document.createElement('div');
    fibers.className = 'wave-fibers';
    const note = document.createElement('p');
    note.className = 'wave-part-note';
    const run = document.createElement('button');
    run.type = 'button';
    run.addEventListener('click', () => runWavePart(part));
    const actions = document.createElement('div');
    actions.className = 'actions';
    actions.append(run);
    item.append(heading, help, fibers, note, actions);
    const tab = document.createElement('button');
    tab.type = 'button';
    tab.className = 'wave-tab';
    tab.setAttribute('role', 'tab');
    tab.id = `wave-tab-${part.key}`;
    tab.setAttribute('aria-controls', `wave-part-${part.key}`);
    tab.addEventListener('click', () => {
      waveSelectedPart = part.key;
      updateWaveParts();
    });
    tabs.append(tab);
    item.id = `wave-part-${part.key}`;
    item.setAttribute('role', 'tabpanel');
    item.setAttribute('aria-labelledby', tab.id);
    item.parts = {title, status, fibers, note, run, tab,
      text: texts[part.key][0], tabText: tabTexts[part.key]};
    list.append(item);
  });
  // one card per fiber (moved to the part that solves it)
  waveFiberCards = {};
  Object.entries(waveFixSets).forEach(([fiber, fixes]) => {
    const card = document.createElement('div');
    card.className = 'wave-fiber';
    card.dataset.fiber = fiber;
    const image = document.createElement('img');
    image.hidden = true;
    image.addEventListener('click', () => {
      if (card.plotEntry) {
        openPlotViewer(currentStage, [card.plotEntry], 0);
      }
    });
    const missing = document.createElement('p');
    missing.className = 'wave-part-note';
    const confirm = document.createElement('label');
    confirm.className = 'wave-confirm';
    const check = document.createElement('input');
    check.type = 'checkbox';
    check.addEventListener('change', () => {
      if (check.checked && card.checkpointId) {
        waveState.confirmed[fiber] = card.checkpointId;
      } else {
        delete waveState.confirmed[fiber];
      }
      // back to the part to act on (the next one once all are confirmed)
      waveSelectedPart = null;
      scheduleDraftSave();
      renderWalkthrough();
    });
    const confirmText = document.createElement('span');
    confirmText.textContent = words.waveConfirmFiber.replace('{0}', fiber);
    confirm.append(check, confirmText);
    card.append(image, missing, confirm, fixes);
    card.parts = {image, missing, confirm, check};
    waveFiberCards[fiber] = card;
  });
  // a fix typed in a card is a setting of the stage (saved in the draft)
  list.oninput = list.onchange = event => {
    if (event.target.closest('.wave-fixes')) {
      updateWaveRun();
      scheduleDraftSave();
    }
  };
}

function updateWaveFiber(card, checkpoint, fixes) {
  // the plot, the confirmation and the fixes of one fiber
  const fiber = card.dataset.fiber;
  const plot = waveFiberPlot(fiber, checkpoint);
  const {image, missing, confirm, check} = card.parts;
  card.plotEntry = plot;
  card.checkpointId = checkpoint?.id || null;
  const changed = waveFixesChanged(fiber, fixes);
  missing.hidden = Boolean(plot) && !changed;
  missing.textContent = changed ? words.waveFixesChanged
    : words.waveNoPlot.replace('{0}', fiber);
  confirm.hidden = !plot;
  const confirmed = Boolean(plot) && !changed &&
    waveState.confirmed[fiber] === checkpoint.id;
  check.checked = confirmed;
  check.disabled = changed || stageRunning;
  card.classList.toggle('is-confirmed', confirmed);
  image.hidden = !plot;
  if (plot && image.dataset.plot !== plot.file) {
    image.dataset.plot = plot.file;
    image.alt = plot.title || plot.file;
    image.title = plot.title || plot.file;
    post('/api/stage-plot', {...inputs(), stage: 'static_wave',
      revision: opened.revision, filename: plot.file}).then(data => {
      if (image.dataset.plot === plot.file) image.src = data.image;
    }).catch(() => { image.hidden = true; });
  }
  return confirmed;
}

function updateWaveParts() {
  // statuses, plots, confirmations and run buttons of the guided parts
  if (!waveState) return;
  const current = waveCurrentCheckpoints();
  const {ref, others, fixes} = waveFibers();
  const blocked = runStageButton.disabled || stageRunning;
  let previousReady = true;
  let previousDone = true;
  // the part to act on: the first not run, or with a fiber to confirm
  let actOn = null;
  const items = [...document.querySelectorAll('#wave-parts .wave-part')];
  items.forEach(item => {
    const part = waveParts.find(entry => entry.key === item.dataset.part);
    const {title, status, fibers, note, run, text} = item.parts;
    const partFibers = part.key === 'reference' ? [ref].filter(Boolean)
      : part.key === 'others' ? others : [];
    title.textContent = text.replace('{0}', partFibers.join(', ') ||
      (part.key === 'others' ? '-' : ''));
    const done = part.steps.every(step => current[step]);
    // the fibers of this part: their plot (from this part's last run)
    const solved = current[part.steps.at(-1)];
    const wanted = partFibers.map(fiber => waveFiberCards[fiber])
      .filter(Boolean);
    wanted.forEach(card => {
      if (card.parentElement !== fibers) fibers.append(card);
    });
    [...fibers.children].forEach(card => {
      if (!wanted.includes(card)) card.remove();
    });
    const confirmed = wanted.map(card => updateWaveFiber(card,
      done ? solved : null, fixes));
    const allConfirmed = confirmed.every(Boolean);
    // runnable once the part before has run and its fibers are confirmed
    const canRun = previousDone && previousReady;
    status.textContent = done ? words.wavePartDone
      : (!previousDone ? words.wavePartWaiting
        : (!previousReady ? words.wavePartConfirmFirst
          : words.wavePartPending));
    item.classList.toggle('is-done', done);
    item.classList.toggle('is-next', canRun && !done);
    item.classList.toggle('is-blocked', !canRun);
    note.hidden = !(part.key === 'others' && !others.length);
    note.textContent = words.waveNoOthers;
    run.textContent = done ? words.wavePartRerun : words.wavePartRun;
    run.className = canRun && !done ? 'primary' : '';
    run.disabled = blocked || !canRun;
    const {tab, tabText} = item.parts;
    tab.textContent = tabText.replace('{0}', partFibers.join(', ') || '-');
    tab.classList.toggle('is-done', done && allConfirmed);
    tab.classList.toggle('is-next', canRun && !(done && allConfirmed));
    tab.classList.toggle('is-blocked', !canRun);
    if (!actOn && canRun && !(done && allConfirmed)) actOn = part.key;
    previousDone = done;
    // every fiber solved so far must be confirmed (not only the last part)
    previousReady = previousReady && allConfirmed;
  });
  // one part on show (the user's choice, else the one to act on)
  const shown = waveSelectedPart || actOn || waveParts.at(-1).key;
  items.forEach(item => {
    const selected = item.dataset.part === shown;
    item.hidden = !selected;
    item.parts.tab.classList.toggle('is-selected', selected);
    item.parts.tab.setAttribute('aria-selected', String(selected));
  });
}

function runWavePart(part) {
  // run the steps of one part, from the checkpoint of the part before
  const current = waveCurrentCheckpoints();
  if (part.from && !current[part.from]) return;
  const {ref, others, fixes} = waveFibers();
  const solved = part.key === 'reference' ? [ref]
    : part.key === 'others' ? others : [];
  // the fibers solved again are checked again (with the fixes used now)
  solved.forEach(fiber => {
    waveState.runFixes[fiber] = JSON.stringify(fixes[fiber] || {});
  });
  waveSelectedPart = part.key;
  scheduleDraftSave();
  runStage({resume: part.from ? current[part.from].id : null,
    stop: part.key === 'write' ? null : part.steps.at(-1)});
}

// ---------------------------------------------------------------------------
// the review stage: every calibration stage with its quality control, key
//   values and review plots, the parameters changed from the base
//   instrument, a mark (and note) per stage and the approval
// ---------------------------------------------------------------------------
function loadReviewState(saved) {
  // marks and notes: the approved decision, else the draft
  const source = saved && typeof saved === 'object' ? saved : {};
  return {marks: {...(source.marks || {})}, notes: {...(source.notes || {})},
    override: source.override === true,
    override_note: typeof source.override_note === 'string'
      ? source.override_note : ''};
}

function reviewStageName(stage) {
  const item = stageItems.get(stage);
  return item ? item.querySelector('span').textContent : stage;
}

function reviewValue(value) {
  // a value as text (lists and objects as JSON, numbers rounded)
  if (value === null || value === undefined) return '—';
  if (typeof value === 'number') {
    return Number.isInteger(value) ? String(value)
      : String(Number(value.toPrecision(6)));
  }
  if (typeof value === 'object') return JSON.stringify(value);
  return String(value);
}

function reviewTable(headings, rows) {
  const table = document.createElement('table');
  table.className = 'review-table';
  const head = table.createTHead().insertRow();
  headings.forEach(text => {
    const cell = document.createElement('th');
    cell.scope = 'col';
    cell.textContent = text;
    head.append(cell);
  });
  const body = table.createTBody();
  rows.forEach(values => {
    const row = body.insertRow();
    values.forEach(value => {
      const cell = row.insertCell();
      if (value instanceof Node) cell.append(value); else cell.textContent = value;
    });
  });
  return table;
}

function reviewFlagText(flag) {
  const fill = (text, ...args) => args.reduce(
    (out, arg, index) => out.replace(`{${index}}`, arg), text);
  switch (flag.code) {
    case 'not_completed': return fill(words.reviewFlagNotCompleted,
      words[flag.status] || flag.status);
    case 'qc_failed': return fill(words.reviewFlagQcFailed, flag.count,
      (flag.names || []).join(', '));
    case 'step_failed': return fill(words.reviewFlagStepFailed, flag.step);
    case 'step_stale': return fill(words.reviewFlagStepStale, flag.step);
    case 'step_not_run': return fill(words.reviewFlagStepNotRun, flag.step);
    case 'orders_missing': return fill(words.reviewFlagOrdersMissing,
      flag.file, flag.solved, flag.total);
    case 'fiber_copied': return fill(words.reviewFlagFiberCopied, flag.file,
      flag.source);
    case 'no_plots': return words.reviewFlagNoPlots;
    default: return flag.code;
  }
}

function renderReviewHeader(data) {
  const header = document.getElementById('review-header');
  const raw = data.header.raw || {};
  const counts = Object.entries(raw.dprtypes || {})
    .map(([name, count]) => `${name} ${count}`).join(', ');
  const rows = [[words.reviewInstrument, data.header.instrument],
    [words.reviewBase, data.header.base_instrument],
    [words.reviewVersion, data.header.apero_version],
    [words.reviewRaw, `${raw.total || 0}${counts ? ` (${counts})` : ''}`]];
  header.replaceChildren(...rows.flatMap(([term, value]) => {
    const dt = document.createElement('dt');
    dt.textContent = term;
    const dd = document.createElement('dd');
    dd.textContent = reviewValue(value);
    return [dt, dd];
  }));
}

function renderReviewParameters(parameters) {
  const holder = document.getElementById('review-parameters');
  const title = document.createElement('h3');
  title.textContent = words.reviewParameters;
  holder.replaceChildren(title);
  const constants = parameters.constants || [];
  const configuration = parameters.configuration || [];
  const statics = parameters.static || [];
  if (!constants.length && !configuration.length && !statics.length) {
    const none = document.createElement('p');
    none.className = 'section-purpose';
    none.textContent = words.reviewNoParameters;
    holder.append(none);
    return;
  }
  const section = (heading, table) => {
    const part = document.createElement('section');
    const name = document.createElement('h4');
    name.textContent = heading;
    part.append(name, table);
    holder.append(part);
  };
  if (constants.length) {
    section(words.reviewConstants, reviewTable(
      [words.reviewName, words.reviewBaseValue, words.reviewNewValue,
        words.reviewUsedBy],
      constants.map(row => [row.name, reviewValue(row.base),
        reviewValue(row.value), row.stages.map(reviewStageName).join(', ')])));
  }
  if (configuration.length) {
    const change = {added: words.reviewAdded, changed: words.reviewChanged,
      removed: words.reviewRemoved};
    section(words.reviewConfiguration, reviewTable(
      [words.reviewName, words.reviewChange, words.reviewBaseValue,
        words.reviewNewValue],
      configuration.map(row => [`${row.kind}: ${row.name}`,
        change[row.change] || row.change, reviewValue(row.base),
        reviewValue(row.value)])));
  }
  if (statics.length) {
    section(words.reviewStatic, reviewTable(
      [words.reviewName, words.reviewBaseValue, words.reviewNewValue,
        words.reviewUsedBy],
      statics.map(row => [row.name, reviewValue(row.base),
        reviewValue(row.value), reviewStageName(row.stage)])));
  }
}

function renderReviewUsed(used) {
  // every constant and setting of each stage, one table per stage
  const holder = document.getElementById('review-used');
  const title = document.createElement('h3');
  title.textContent = words.reviewUsed;
  const help = document.createElement('p');
  help.className = 'section-purpose';
  help.textContent = words.reviewUsedHelp;
  const filter = document.createElement('label');
  filter.className = 'review-used-filter';
  const only = document.createElement('input');
  only.type = 'checkbox';
  only.addEventListener('change', () =>
    holder.classList.toggle('only-changed', only.checked));
  filter.append(only, ` ${words.reviewUsedChanged}`);
  holder.classList.remove('only-changed');
  holder.replaceChildren(title, help, filter);
  (used || []).forEach(stage => {
    const rows = stage.groups.flatMap(group =>
      group.rows.map(row => ({...row, group: group.group})));
    if (!rows.length) return;
    const changed = rows.filter(row => row.changed).length;
    const details = document.createElement('details');
    const summary = document.createElement('summary');
    summary.textContent = `${reviewStageName(stage.stage)} — ` +
      words.reviewUsedCount.replace('{0}', rows.length)
        .replace('{1}', changed);
    if (changed) summary.classList.add('has-changes');
    details.append(summary);
    const table = reviewTable(
      [words.reviewGroup, words.reviewName, words.reviewValue,
        words.reviewBaseValue],
      rows.map(row => {
        const name = document.createElement('span');
        name.textContent = row.name.startsWith(`${row.group}.`)
          ? row.name.slice(row.group.length + 1) : row.name;
        if (row.description) name.title = row.description;
        return [row.group, name, reviewValue(row.value),
          row.changed ? reviewValue(row.default) : ''];
      }));
    [...table.tBodies[0].rows].forEach((row, index) =>
      row.classList.toggle('is-changed', rows[index].changed));
    details.append(table);
    holder.append(details);
  });
}

function reviewQcTable(rows) {
  // failures first; long lists show the failures and a few passes
  const sorted = rows.slice().sort((a, b) => Number(a.passed) -
    Number(b.passed));
  const make = list => reviewTable(
    [words.reviewStep, words.reviewName, words.reviewValue, words.reviewRule,
      words.reviewResult],
    list.map(row => {
      const result = document.createElement('span');
      result.className = row.passed ? 'review-pass' : 'review-fail';
      result.textContent = row.passed ? words.reviewPassed
        : words.reviewCheckFailed;
      return [[row.step, row.level].filter(Boolean).join(' ') || row.file ||
        '', row.name, reviewValue(row.value), row.logic === 'None' ? '' :
        row.logic, result];
    }));
  const holder = document.createElement('div');
  const limit = Math.max(12, sorted.filter(row => !row.passed).length);
  holder.append(make(sorted.slice(0, limit)));
  if (sorted.length > limit) {
    const more = document.createElement('button');
    more.type = 'button';
    more.className = 'review-more';
    more.textContent = words.reviewShowQc.replace('{0}', sorted.length);
    more.addEventListener('click', () => holder.replaceChildren(make(sorted)));
    holder.append(more);
  }
  return holder;
}

function reviewPlotGrid(stage, plots) {
  const grid = document.createElement('div');
  grid.className = 'review-plots';
  plots.forEach((plot, index) => {
    const figure = document.createElement('figure');
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'review-plot';
    button.title = plot.title;
    const image = document.createElement('img');
    image.alt = plot.title;
    image.loading = 'lazy';
    button.append(image);
    button.addEventListener('click', () => openPlotViewer(stage, plots, index));
    const caption = document.createElement('figcaption');
    const name = document.createElement('strong');
    name.textContent = plot.run ? `${plot.run} · ${plot.title}` : plot.title;
    const check = document.createElement('span');
    check.textContent = plot.check;
    caption.append(name, check);
    figure.append(button, caption);
    figure.dataset.file = plot.file;
    grid.append(figure);
  });
  return grid;
}

function loadReviewThumbnails(card) {
  // the plot images of a stage, when its card is first opened
  if (card.dataset.loaded) return;
  card.dataset.loaded = '1';
  card.querySelectorAll('.review-plots figure').forEach(figure => {
    post('/api/stage-plot', {...inputs(), stage: card.dataset.stage,
      revision: opened.revision, filename: figure.dataset.file})
      .then(data => { figure.querySelector('img').src = data.image; })
      .catch(() => null);
  });
}

function renderReviewStage(stage) {
  const card = document.createElement('li');
  card.className = 'review-stage';
  card.dataset.stage = stage.stage;
  const details = document.createElement('details');
  const summary = document.createElement('summary');
  const name = document.createElement('strong');
  name.textContent = reviewStageName(stage.stage);
  const badges = document.createElement('span');
  badges.className = 'review-badges';
  ['error', 'warning'].forEach(level => {
    const count = stage.flags.filter(flag => flag.level === level).length;
    if (!count) return;
    const badge = document.createElement('span');
    badge.className = `review-badge is-${level}`;
    badge.textContent = String(count);
    badges.append(badge);
  });
  const mark = document.createElement('span');
  mark.className = 'review-mark-state';
  summary.append(name, badges, mark);
  details.append(summary);
  const meta = document.createElement('p');
  meta.className = 'section-purpose';
  meta.textContent = `${words[stage.status] || stage.status} · ` +
    words.reviewAttempts.replace('{0}', stage.attempts.count)
      .replace('{1}', stage.attempts.failed);
  details.append(meta);
  if (stage.flags.length) {
    const flags = document.createElement('ul');
    flags.className = 'review-flags';
    stage.flags.forEach(flag => {
      const item = document.createElement('li');
      item.className = `is-${flag.level}`;
      item.textContent = reviewFlagText(flag);
      flags.append(item);
    });
    details.append(flags);
  }
  const heading = text => {
    const title = document.createElement('h4');
    title.textContent = text;
    details.append(title);
  };
  heading(words.reviewQc);
  if (stage.qc.length) {
    details.append(reviewQcTable(stage.qc));
  } else {
    const none = document.createElement('p');
    none.className = 'section-purpose';
    none.textContent = words.reviewNoQc;
    details.append(none);
  }
  if (stage.numbers.length) {
    heading(words.reviewNumbers);
    details.append(reviewTable([words.reviewName, words.reviewValue, 'File'],
      stage.numbers.map(row => [`${row.label} (${row.key})`,
        reviewValue(row.value), row.file])));
  }
  heading(words.reviewPlots);
  if (stage.plots.length) details.append(reviewPlotGrid(stage.stage,
    stage.plots));
  if (stage.missing_plots.length) {
    const missing = document.createElement('p');
    missing.className = 'section-purpose';
    missing.textContent = words.reviewMissingPlots.replace('{0}',
      stage.missing_plots.join(', '));
    details.append(missing);
  }
  // the mark and note of the stage
  const choose = document.createElement('fieldset');
  choose.className = 'review-mark';
  [['ok', words.reviewMarkOk], ['attention', words.reviewMarkAttention]]
    .forEach(([value, text]) => {
      const label = document.createElement('label');
      const input = document.createElement('input');
      input.type = 'radio';
      input.name = `review-mark-${stage.stage}`;
      input.value = value;
      input.checked = reviewState.marks[stage.stage] === value;
      input.addEventListener('change', () => {
        reviewState.marks[stage.stage] = value;
        updateReview();
        scheduleDraftSave();
        // a stage that looks right is done: move on to the next one
        if (value === 'ok') nextReviewStage(card);
      });
      label.append(input, ` ${text}`);
      choose.append(label);
    });
  const noteLabel = document.createElement('label');
  noteLabel.className = 'review-note-label';
  noteLabel.textContent = `${words.reviewNote} — ${words.reviewNoteHelp}`;
  const note = document.createElement('textarea');
  note.rows = 2;
  note.maxLength = 4000;
  note.value = reviewState.notes[stage.stage] || '';
  note.addEventListener('input', () => {
    reviewState.notes[stage.stage] = note.value;
    updateReview();
    scheduleDraftSave();
  });
  noteLabel.append(note);
  choose.append(noteLabel);
  details.append(choose);
  const next = document.createElement('button');
  next.type = 'button';
  next.className = 'review-next';
  next.textContent = words.reviewNext;
  next.addEventListener('click', () => nextReviewStage(card));
  details.append(next);
  // one stage open at a time (see openFirstReviewStage)
  details.open = false;
  details.addEventListener('toggle', () => {
    if (details.open) loadReviewThumbnails(card);
  });
  card.append(details);
  return card;
}

function openReviewStage(card) {
  // open one stage card and bring it into view
  const details = card.querySelector('details');
  details.open = true;
  loadReviewThumbnails(card);
  card.scrollIntoView({block: 'start', behavior: 'smooth'});
}

function openFirstReviewStage() {
  // the first stage still to mark (none when all are marked)
  const cards = [...document.querySelectorAll('.review-stage')];
  const first = cards.find(card => !reviewState.marks[card.dataset.stage]);
  if (first) {
    first.querySelector('details').open = true;
    loadReviewThumbnails(first);
  }
}

function nextReviewStage(card) {
  // close this stage and open the next one still to mark (after it, then
  //   from the top); with every stage marked, go to the approval
  card.querySelector('details').open = false;
  const cards = [...document.querySelectorAll('.review-stage')];
  const index = cards.indexOf(card);
  const order = cards.slice(index + 1).concat(cards.slice(0, index));
  const next = order.find(item => !reviewState.marks[item.dataset.stage]);
  if (next) {
    openReviewStage(next);
  } else {
    document.getElementById('review-approve')
      .scrollIntoView({block: 'center', behavior: 'smooth'});
  }
}

function updateReview() {
  // marks done, the override and the approval button
  if (!reviewData) return;
  const stages = reviewData.stages;
  const done = stages.filter(stage => reviewState.marks[stage.stage]);
  document.getElementById('review-marked').textContent =
    words.reviewMarked.replace('{0}', done.length)
      .replace('{1}', stages.length);
  document.querySelectorAll('.review-stage').forEach(card => {
    const mark = reviewState.marks[card.dataset.stage];
    const label = card.querySelector('.review-mark-state');
    label.textContent = mark === 'ok' ? words.reviewMarkOk
      : mark === 'attention' ? words.reviewMarkAttention : '';
    card.classList.toggle('is-ok', mark === 'ok');
    card.classList.toggle('is-attention', mark === 'attention');
  });
  const blocking = reviewData.summary.blocking;
  const override = document.getElementById('review-override');
  override.hidden = !blocking.overridable.length;
  document.getElementById('review-override-check').checked =
    reviewState.override;
  const notesMissing = stages.some(stage =>
    reviewState.marks[stage.stage] === 'attention' &&
    !(reviewState.notes[stage.stage] || '').trim());
  const approved = reviewData.decision?.approved === true &&
    currentStep()?.status === 'completed';
  const button = document.getElementById('review-approve');
  button.textContent = approved ? words.reviewApproved : words.reviewApprove;
  button.disabled = approved || done.length !== stages.length ||
    notesMissing || blocking.hard.length > 0 ||
    (blocking.overridable.length > 0 && (!reviewState.override ||
      !reviewState.override_note.trim()));
}

function currentStep() {
  return visibleSteps.find(step => step.id === currentStage);
}

async function loadReview() {
  const loading = document.getElementById('review-loading');
  loading.textContent = words.reviewLoading;
  loading.hidden = false;
  document.getElementById('review-message').textContent = '';
  const selectedWorkspace = opened?.workspace_id;
  try {
    const data = await post('/api/review', inputs());
    if (!opened || opened.workspace_id !== selectedWorkspace ||
        currentStage !== 'review') return;
    reviewData = data;
    const approved = data.decision?.approved === true ? data.decision : null;
    reviewState = loadReviewState(approved || opened?.uiDraft?.review_state);
    renderReviewHeader(data);
    renderReviewParameters(data.parameters);
    renderReviewUsed(data.parameters.used);
    document.getElementById('review-stages').replaceChildren(
      ...data.stages.map(renderReviewStage));
    openFirstReviewStage();
    document.getElementById('review-override-note').value =
      reviewState.override_note;
    updateReview();
  } catch (error) {
    document.getElementById('review-message').textContent =
      showError(error.message || words.failure);
  } finally {
    loading.hidden = true;
  }
}

function showReviewPanel(show) {
  document.getElementById('review-panel').hidden = !show;
  if (!show) return;
  document.getElementById('review-intro').textContent = words.reviewIntro;
  document.getElementById('review-override-warning').textContent =
    words.reviewOverrideWarning;
  document.getElementById('review-override-label').textContent =
    words.reviewOverride;
  document.querySelector('#review-override .review-note-label').textContent =
    words.reviewNote;
  const report = document.getElementById('review-report');
  report.textContent = words.reviewReport;
  report.hidden = false;
  loadReview();
}

document.getElementById('review-override-check')
  .addEventListener('change', event => {
    if (!reviewState) return;
    reviewState.override = event.target.checked;
    updateReview();
    scheduleDraftSave();
  });
document.getElementById('review-override-note')
  .addEventListener('input', event => {
    if (!reviewState) return;
    reviewState.override_note = event.target.value;
    updateReview();
    scheduleDraftSave();
  });
document.getElementById('review-report').addEventListener('click', async event => {
  // the PDF report (the approved review, or these draft marks)
  if (!opened || currentStage !== 'review') return;
  const button = event.currentTarget;
  const message = document.getElementById('review-message');
  message.textContent = '';
  button.disabled = true;
  try {
    const result = await post('/api/review-report', {...inputs(),
      decision: reviewState || {}});
    // decoded here (the page may not fetch data: URLs)
    const bytes = Uint8Array.from(atob(result.data.split(',')[1]),
      char => char.charCodeAt(0));
    const blob = new Blob([bytes], {type: 'application/pdf'});
    const link = document.createElement('a');
    link.href = URL.createObjectURL(blob);
    link.download = result.filename;
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(link.href), 60000);
  } catch (error) {
    message.textContent = showError(error.message || words.failure);
  } finally {
    button.disabled = false;
  }
});
document.getElementById('review-approve').addEventListener('click', async () => {
  if (!opened || currentStage !== 'review' || !reviewState) return;
  const message = document.getElementById('review-message');
  message.textContent = '';
  try {
    if (!await saveDraftNow()) return;
    await post('/api/transition', {...inputs(), revision: opened.revision,
      stage: 'review', status: 'completed', decision: reviewState});
    await refreshWorkspace();
  } catch (error) {
    message.textContent = showError(error.message || words.failure);
  }
});

// ---------------------------------------------------------------------------
// Publish (see publish.py): dry run, file viewer, publish, check, git, assets
// ---------------------------------------------------------------------------
let publishData = null;
let publishTimer = null;
const publishStatusText = () => ({done: words.publishDone,
  skipped: words.publishSkipped, failed: words.publishFailed,
  running: words.publishRunning, pending: words.publishNotDone});

function showPublishPanel(show) {
  document.getElementById('publish-panel').hidden = !show;
  if (publishTimer) { clearTimeout(publishTimer); publishTimer = null; }
  if (show) loadPublish();
}

async function publishPost(route, data = {}) {
  const message = document.getElementById('publish-message');
  message.textContent = '';
  try {
    return await post(route, {...inputs(), ...data});
  } catch (error) {
    message.textContent = showError(error.message || words.failure);
    return null;
  }
}

async function loadPublish() {
  const selectedWorkspace = opened?.workspace_id;
  const data = await publishPost('/api/publish');
  if (!data || !opened || opened.workspace_id !== selectedWorkspace ||
      currentStage !== 'publish') return;
  publishData = data;
  renderPublish();
  if (data.steps?.assets?.status === 'running') {
    publishTimer = setTimeout(loadPublish, 5000);
  }
}

function publishMegabytes(bytes) {
  return (bytes / 1e6).toFixed(0);
}

function publishBadge(item) {
  const badges = [];
  if (item.kind === 'new') badges.push(['new', words.publishNew]);
  if (item.kind === 'edit') badges.push(['edit', words.publishEdited]);
  if (item.kind === 'asset') {
    const status = {new: words.publishOnboarding,
      changed: words.publishOnboarding, base: words.publishBase,
      renamed: words.publishRenamed}[item.status];
    badges.push([item.status === 'base' ? 'base' : 'asset',
      status || words.publishAsset]);
  }
  if (item.edited) badges.push(['user', words.publishEditedByYou]);
  return badges.map(([cls, text]) =>
    `<span class="publish-badge ${cls}">${GUI.esc(text)}</span>`).join('');
}

// the publication's file browser: summary cards (also filters), a search
//   box and a folder tree (open folders and the filter survive a refresh)
const publishBrowser = {filter: 'all', text: '', open: null};
const PUBLISH_FILTERS = {
  all: () => true,
  code: file => file.kind === 'new',
  edit: file => file.kind === 'edit',
  asset: file => file.kind === 'asset',
  onboarding: file => file.kind === 'asset' &&
    (file.status === 'new' || file.status === 'changed'),
  user: file => Boolean(file.edited),
};
const ICON_CHEVRON = '<svg viewBox="0 0 16 16" aria-hidden="true">' +
  '<path d="M6 3.5 10.5 8 6 12.5" fill="none" stroke="currentColor" ' +
  'stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>';
const ICON_FOLDER = '<svg viewBox="0 0 16 16" aria-hidden="true">' +
  '<path d="M1.5 4.2c0-.8.6-1.4 1.4-1.4h3.3l1.5 1.6h5.4c.8 0 1.4.6 1.4 1.4' +
  'v6.3c0 .8-.6 1.4-1.4 1.4H2.9c-.8 0-1.4-.6-1.4-1.4z" ' +
  'fill="currentColor"/></svg>';

function publishFileType(path) {
  const name = path.split('/').pop();
  const dot = name.lastIndexOf('.');
  const ext = dot > 0 ? name.slice(dot + 1).toLowerCase() : '';
  const cls = ext === 'py' ? 'py' : ['yaml', 'yml', 'ini', 'cfg'].includes(ext)
    ? 'conf' : ['fits', 'fit', 'fz'].includes(ext) ? 'fits' :
    ['csv', 'dat', 'txt', 'md', 'mas', 'meta'].includes(ext) ? 'data' : 'other';
  return {cls, label: (ext || 'file').slice(0, 4).toUpperCase()};
}

function publishTreeData(files) {
  const root = {folders: new Map(), files: [], size: 0, count: 0};
  files.forEach(item => {
    let node = root;
    node.size += item.size; node.count++;
    item.path.split('/').slice(0, -1).forEach(part => {
      if (!node.folders.has(part)) {
        node.folders.set(part, {folders: new Map(), files: [], size: 0,
          count: 0});
      }
      node = node.folders.get(part);
      node.size += item.size; node.count++;
    });
    node.files.push(item);
  });
  return root;
}

function publishTree(files) {
  const box = document.createDocumentFragment();
  if (publishBrowser.open === null) publishBrowser.open = new Set();
  // summary cards (each one filters the list)
  const sum = test => files.filter(test);
  const tiles = [
    ['code', words.publishCodeTile],
    ['edit', words.publishEditTile],
    ['asset', words.publishAssetTile],
    ['onboarding', words.publishOnboarding],
    ['user', words.publishEditedByYou],
  ].map(([key, label]) => {
    const chosen = sum(PUBLISH_FILTERS[key]);
    if (key === 'user' && !chosen.length) return '';
    const bytes = chosen.reduce((total, file) => total + file.size, 0);
    return `<button type="button" class="ptile ptile-${key}` +
      `${publishBrowser.filter === key ? ' active' : ''}" ` +
      `data-ptile="${key}" aria-pressed="${publishBrowser.filter === key}">` +
      `<span class="ptile-value">${chosen.length}</span>` +
      `<span class="ptile-label">${GUI.esc(label)}</span>` +
      `<span class="ptile-sub">${GUI.esc(publishSize(bytes))}</span></button>`;
  }).join('');
  const head = document.createElement('div');
  head.className = 'publish-browser-head';
  head.innerHTML = `<div class="ptiles">${tiles}</div>` +
    `<div class="ptoolbar"><label class="psearch"><span aria-hidden="true">` +
    `⌕</span><input type="search" placeholder="${GUI.esc(words.publishFilter)}"` +
    ` aria-label="${GUI.esc(words.publishFilter)}" value="` +
    `${GUI.esc(publishBrowser.text)}"></label>` +
    `<button type="button" class="pchip${publishBrowser.filter === 'all' ?
      ' active' : ''}" data-ptile="all">${GUI.esc(words.publishAll)} ` +
    `<span>${files.length}</span></button><span class="pspacer"></span>` +
    `<button type="button" class="pghost" data-pfold="open">` +
    `${GUI.esc(words.publishExpand)}</button><button type="button" ` +
    `class="pghost" data-pfold="close">${GUI.esc(words.publishCollapse)}` +
    `</button></div>`;
  const tree = document.createElement('div');
  tree.className = 'ptree';
  tree.setAttribute('role', 'tree');
  box.append(head, tree);
  const paint = () => {
    const text = publishBrowser.text.trim().toLowerCase();
    const shown = files.filter(file =>
      PUBLISH_FILTERS[publishBrowser.filter](file) &&
      (!text || file.path.toLowerCase().includes(text)));
    // a filter shows every match (all folders open)
    const filtering = Boolean(text) || publishBrowser.filter !== 'all';
    tree.replaceChildren(shown.length ?
      publishTreeNodes(publishTreeData(shown), '', 0, filtering) :
      Object.assign(document.createElement('p'), {className: 'ptree-empty',
        textContent: words.publishNoMatch}));
  };
  head.querySelectorAll('[data-ptile]').forEach(button =>
    button.addEventListener('click', () => {
      const key = button.dataset.ptile;
      publishBrowser.filter = publishBrowser.filter === key ? 'all' : key;
      const parent = tree.parentNode;
      parent.replaceChildren(publishTree(files));
    }));
  const search = head.querySelector('input');
  search.addEventListener('input', () => {
    publishBrowser.text = search.value; paint();
  });
  head.querySelectorAll('[data-pfold]').forEach(button =>
    button.addEventListener('click', () => {
      const open = button.dataset.pfold === 'open';
      tree.querySelectorAll('details').forEach(details => {
        details.open = open;
      });
    }));
  paint();
  return box;
}

function publishTreeNodes(node, prefix, depth, filtering) {
  const list = document.createElement('div');
  list.className = depth ? 'ptree-children' : 'ptree-root';
  [...node.folders.entries()].forEach(([name, child]) => {
    // a chain of single folders is shown as one path
    let label = name;
    let inner = child;
    while (!inner.files.length && inner.folders.size === 1) {
      const [next, nextChild] = [...inner.folders.entries()][0];
      label += '/' + next;
      inner = nextChild;
    }
    const path = prefix + label;
    const details = document.createElement('details');
    details.className = 'ptree-folder';
    const remembered = publishBrowser.open.has(path) ? true :
      publishBrowser.open.has('-' + path) ? false : null;
    details.open = filtering || (remembered !== null ? remembered :
      depth < 2 && !path.includes('apero-assets/'));
    const parts = label.split('/');
    const lead = parts.slice(0, -1).map(part => GUI.esc(part) + '/').join('');
    details.innerHTML = `<summary class="ptree-row" role="treeitem">` +
      `<span class="ptree-chevron">${ICON_CHEVRON}</span>` +
      `<span class="ptree-icon folder">${ICON_FOLDER}</span>` +
      `<span class="ptree-name"><span class="ptree-lead">${lead}</span>` +
      `${GUI.esc(parts[parts.length - 1])}</span>` +
      `<span class="ptree-count">${inner.count}</span>` +
      `<span class="ptree-size">${GUI.esc(publishSize(inner.size))}</span>` +
      '</summary>';
    details.addEventListener('toggle', () => {
      if (filtering) return;
      publishBrowser.open.delete(details.open ? '-' + path : path);
      publishBrowser.open.add(details.open ? path : '-' + path);
    });
    details.append(publishTreeNodes(inner, path + '/', depth + 1, filtering));
    list.append(details);
  });
  node.files.forEach(file => {
    const type = publishFileType(file.path);
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'publish-file ptree-row';
    button.setAttribute('role', 'treeitem');
    button.title = file.path;
    button.innerHTML = `<span class="ptree-chevron"></span>` +
      `<span class="ptree-type ${type.cls}">${GUI.esc(type.label)}</span>` +
      `<span class="ptree-name">${GUI.esc(file.path.split('/').pop())}</span>` +
      `<span class="ptree-badges">${publishBadge(file)}</span>` +
      `<span class="ptree-size">${GUI.esc(publishSize(file.size))}</span>`;
    button.addEventListener('click', () => openPublishFile(file));
    list.append(button);
  });
  return list;
}

function publishSize(bytes) {
  if (bytes >= 1e6) return `${(bytes / 1e6).toFixed(1)} MB`;
  if (bytes >= 1e3) return `${(bytes / 1e3).toFixed(1)} kB`;
  return `${bytes} B`;
}

function publishNotice(cls, html) {
  const box = document.createElement('div');
  box.className = `publish-notice ${cls}`;
  box.innerHTML = html;
  return box;
}

function renderPublish() {
  const data = publishData;
  const plan = data.plan;
  const published = data.published;
  const steps = data.steps || {};
  const committed = steps.commit?.status === 'done';
  const stageDone = currentStep()?.status === 'completed';
  const dryRun = document.getElementById('publish-dry-run');
  dryRun.textContent = plan ? words.publishDryRunAgain : words.publishDryRun;
  dryRun.disabled = published;
  document.getElementById('publish-plan').hidden = !plan;
  if (plan) {
    const totals = plan.totals;
    document.getElementById('publish-totals').textContent =
      words.publishTotals.replace('{0}', totals.new)
        .replace('{1}', totals.edit).replace('{2}', totals.assets)
        .replace('{3}', publishMegabytes(totals.asset_bytes))
        .replace('{4}', totals.onboarding);
    const notices = [];
    if (plan.conflicts.length) {
      notices.push(publishNotice('bad', `<p>${GUI.esc(words.publishConflicts)}` +
        '</p><ul>' + plan.conflicts.map(item => `<li><code>` +
        `${GUI.esc(item.path)}</code>: ${GUI.esc(item.reason)}</li>`).join('') +
        '</ul>'));
    }
    if (plan.uncommitted.length) {
      notices.push(publishNotice('warn', GUI.esc(words.publishUncommitted
        .replace('{0}', plan.uncommitted.join(', ')))));
    }
    if (plan.excluded.length) {
      notices.push(publishNotice('', GUI.esc(words.publishExcluded.replace(
        '{0}', plan.excluded.map(item => item.path.split('/').pop())
          .join(', ')))));
    }
    if (plan.kept.length) {
      const kept = publishNotice('', `<details><summary>${GUI.esc(
        words.publishKept.replace('{0}', plan.kept.length))}</summary>` +
        '<ul class="publish-kept">' + plan.kept.map(item => `<li><code>` +
        `${GUI.esc(item.path.split('/').pop())}:${item.line}</code> ` +
        `${GUI.esc(item.text)}</li>`).join('') + '</ul></details>');
      notices.push(kept);
    }
    document.getElementById('publish-notices').replaceChildren(...notices);
    document.getElementById('publish-tree').replaceChildren(
      publishTree(plan.files));
    const apply = document.getElementById('publish-apply');
    apply.hidden = published;
    apply.disabled = plan.conflicts.length > 0;
    document.getElementById('publish-undo').hidden = !published || committed ||
      stageDone;
    document.getElementById('publish-done').textContent = published ?
      words.publishPublished.replace('{0}', data.checkout) : '';
  }
  document.getElementById('publish-after').hidden = !published;
  if (!published) return;
  document.querySelectorAll('[data-publish-step]').forEach(row => {
    const state = steps[row.dataset.publishStep] || {status: 'pending'};
    const status = row.querySelector('.publish-status');
    status.textContent = publishStatusText()[state.status] || state.status;
    status.className = `publish-status ${state.status}`;
  });
  renderPublishChecks(data.verify);
  const commitText = document.getElementById('publish-commit-text');
  const prText = document.getElementById('publish-pr-text');
  if (data.messages && document.activeElement !== commitText &&
      document.activeElement !== prText) {
    commitText.value = data.messages.commit;
    prText.value = data.messages.pr;
  }
  renderPublishGit(data.git, steps);
  document.getElementById('publish-assets-command').textContent =
    data.assets?.command || '';
  const log = document.getElementById('publish-assets-log');
  log.textContent = steps.assets?.output || '';
  log.hidden = !log.textContent;
  document.getElementById('publish-assets').disabled =
    steps.assets?.status === 'running';
  const finish = document.getElementById('publish-finish');
  finish.textContent = stageDone ? words.publishComplete : words.publishFinish;
  finish.disabled = stageDone || Object.values(steps).some(state =>
    !['done', 'skipped'].includes(state.status));
}

function renderPublishChecks(report) {
  const list = document.getElementById('publish-checks');
  if (!report) { list.replaceChildren(); return; }
  const items = report.checks.map(check => {
    const item = document.createElement('li');
    item.className = check.ok ? 'ok' : 'bad';
    item.innerHTML = `<strong>${check.ok ? '✓' : '✗'} ${GUI.esc(check.name)}` +
      `</strong> ${GUI.esc(check.detail || '')}`;
    return item;
  });
  if (report.mismatches?.length) {
    const item = document.createElement('li');
    item.className = 'bad';
    item.innerHTML = `<details open><summary>${GUI.esc(
      words.publishMismatches)}</summary><ul>` + report.mismatches.map(row =>
      `<li><code>${GUI.esc(row.name)}</code>: ${GUI.esc(JSON.stringify(
        row.expected))} → ${GUI.esc(JSON.stringify(row.value))}</li>`)
      .join('') + '</ul></details>';
    items.push(item);
  }
  list.replaceChildren(...items);
}

function renderPublishGit(git, steps) {
  const list = document.getElementById('publish-git');
  if (!git) { list.replaceChildren(); return; }
  const titles = {branch: words.publishBranch.replace('{0}', git.branch),
    commit: words.publishCommit, push: words.publishPush,
    pr: words.publishPr};
  list.replaceChildren(...git.steps.map(step => {
    const state = steps[step.step] || {status: 'pending'};
    const item = document.createElement('li');
    item.className = 'publish-step';
    item.dataset.publishStep = step.step;
    let body = `<span class="publish-status ${state.status}">` +
      `${GUI.esc(publishStatusText()[state.status] || state.status)}</span>` +
      `<strong>${GUI.esc(titles[step.step])}</strong>`;
    if (step.command) {
      body += `<code class="publish-command">${GUI.esc(step.command)}</code>` +
        `<button type="button" data-action="copy">${GUI.esc(
          words.publishCopy)}</button>` +
        `<button type="button" data-action="run">${GUI.esc(
          words.publishRun)}</button>`;
    } else if (step.url) {
      body += `<span>${GUI.esc(words.publishNoGh)} <a href="${GUI.esc(
        step.url)}" target="_blank" rel="noopener">${GUI.esc(step.url)}` +
        '</a></span>';
    }
    body += `<button type="button" data-action="done">${GUI.esc(
      words.publishMarkDone)}</button><button type="button" ` +
      `data-action="skip">${GUI.esc(words.publishSkip)}</button>`;
    if (state.output) {
      body += `<pre class="publish-output">${GUI.esc(state.output)}</pre>`;
    }
    item.innerHTML = body;
    item.querySelectorAll('[data-action]').forEach(button =>
      button.addEventListener('click', () =>
        publishGitAction(step, button.dataset.action, button)));
    return item;
  }));
}

async function publishGitAction(step, action, button) {
  if (action === 'copy') {
    await copyPublishText(step.command, button);
    return;
  }
  if (action === 'run') {
    if (!window.confirm(words.publishGitConfirm.replace('{0}',
      publishData.checkout) + '\n\n' + step.command)) return;
    // git uses the saved texts
    if (step.step === 'commit' || step.step === 'pr') {
      if (!await savePublishTexts()) return;
    }
    button.disabled = true;
    await publishPost('/api/publish-git', {step: step.step});
  } else {
    await publishPost('/api/publish-step', {step: step.step,
      status: action === 'done' ? 'done' : 'skipped'});
  }
  await loadPublish();
}

async function copyPublishText(text, button) {
  try {
    await navigator.clipboard.writeText(text);
    GUI.toast(words.publishCopied, 'ok', 1500);
  } catch (error) {
    showError(error.message || words.failure);
  }
}

async function savePublishTexts() {
  const result = await publishPost('/api/publish-messages', {
    commit: document.getElementById('publish-commit-text').value,
    pr: document.getElementById('publish-pr-text').value});
  return Boolean(result);
}

async function openPublishFile(item) {
  if (item.view === 'fits') {
    // the shared viewer (header / image / table / plot); the server maps
    //   the publication path to the file
    GUI.viewFits(item.path, {download: false});
    return;
  }
  if (item.view !== 'text') {
    GUI.dialog({id: 'publish-file', title: item.path, narrow: true,
      body: `<p>${GUI.esc(words.publishBinary)}</p>`,
      buttons: [{label: words.done, cls: 'primary'}]});
    return;
  }
  const file = await publishPost('/api/publish-file', {path: item.path});
  if (!file) return;
  const locked = publishData?.published;
  const tabs = file.diff !== null ? `<div class="controltabbar">` +
    `<button type="button" data-publish-tab="changes" class="active">` +
    `${GUI.esc(words.publishChanges)}</button><button type="button" ` +
    `data-publish-tab="text">${GUI.esc(words.publishText)}</button></div>` : '';
  const body = tabs + (file.diff !== null ? `<pre class="publish-diff">` +
    publishDiffHtml(file.diff) + '</pre>' : '') +
    `<div class="publish-code"${file.diff !== null ? ' hidden' : ''}>` +
    `<pre class="publish-highlight" aria-hidden="true"><code></code></pre>` +
    `<textarea class="publish-editor" spellcheck="false" wrap="off"` +
    `${file.editable && !locked ? '' : ' readonly'}></textarea></div>`;
  const buttons = [];
  if (file.editable && !locked) {
    buttons.push({label: words.publishSave, cls: 'primary',
      onclick: async close => {
        const text = document.querySelector('#publish-file .publish-editor')
          .value;
        if (await publishPost('/api/publish-edit', {path: item.path, text})) {
          close(); await loadPublish();
        }
      }});
    if (file.edited) {
      buttons.push({label: words.publishRevert, onclick: async close => {
        if (await publishPost('/api/publish-edit', {path: item.path,
          text: null})) { close(); await loadPublish(); }
      }});
    }
  }
  buttons.push({label: words.done});
  GUI.dialog({id: 'publish-file', title: item.path, wide: true, body,
    buttons});
  const dialog = document.getElementById('publish-file');
  publishCodeEditor(dialog.querySelector('.publish-code'), file.text,
    codeLanguage(item.path));
  dialog.querySelectorAll('[data-publish-tab]').forEach(button =>
    button.addEventListener('click', () => {
      const text = button.dataset.publishTab === 'text';
      dialog.querySelector('.publish-code').hidden = !text;
      dialog.querySelector('.publish-diff').hidden = text;
      dialog.querySelectorAll('[data-publish-tab]').forEach(other =>
        other.classList.toggle('active', other === button));
    }));
}

// ---------------------------------------------------------------------------
// code view of the publication's text files: a highlighted copy of the text
//   under a transparent textarea (so the file stays editable)
// ---------------------------------------------------------------------------
const PY_KEYWORDS = new Set(('and as assert async await break class continue ' +
  'def del elif else except finally for from global if import in is lambda ' +
  'nonlocal not or pass raise return try while with yield match case')
  .split(' '));
const PY_CONSTANTS = new Set(['True', 'False', 'None', 'Ellipsis',
  'NotImplemented']);
const PY_BUILTINS = new Set(('abs all any bool bytes callable chr dict dir ' +
  'divmod enumerate filter float format frozenset getattr hasattr hash hex ' +
  'id input int isinstance issubclass iter len list map max min next object ' +
  'oct open ord pow print property range repr reversed round set setattr ' +
  'slice sorted staticmethod classmethod str sum super tuple type vars zip ' +
  'Exception ValueError TypeError KeyError IndexError RuntimeError ' +
  'AttributeError ImportError OSError FileNotFoundError NotImplementedError ' +
  'StopIteration').split(' '));
// 1 comment, 2 string (an unclosed triple quote runs to the end of the
//   text), 3 decorator, 4 number, 5 name
const PY_TOKENS = /(#[^\n]*)|((?:[rRbBuUfF]{1,2})?(?:'''[\s\S]*?(?:'''|(?![\s\S]))|"""[\s\S]*?(?:"""|(?![\s\S]))|'(?:\\.|[^'\\\n])*'?|"(?:\\.|[^"\\\n])*"?))|(^[ \t]*@[A-Za-z_][\w.]*)|(\b(?:0[xXoObB][\da-fA-F_]+|\d[\d_]*\.?[\d_]*(?:[eE][+-]?\d+)?j?)\b|\.\d+\b)|([A-Za-z_]\w*)/gm;
// a yaml / ini value: string, trailing comment, constant, number, other
const VALUE_TOKENS = /("(?:\\.|[^"\\])*"?|'[^']*'?)|(\s+[#;].*$|^[#;].*$)|(\b(?:true|false|null|none|yes|no|True|False|None)\b)|(-?\b\d[\d_]*\.?\d*(?:[eE][+-]?\d+)?\b)|([^"'#;\w\s-]+|\s|\w+|[-#;])/g;

function codeLanguage(path) {
  const name = String(path || '').toLowerCase();
  if (name.endsWith('.py')) return 'python';
  if (name.endsWith('.yaml') || name.endsWith('.yml')) return 'yaml';
  if (name.endsWith('.ini') || name.endsWith('.cfg')) return 'ini';
  return 'text';
}

function codeSpan(cls, text) {
  return `<span class="tok-${cls}">${GUI.esc(text)}</span>`;
}

function highlightPython(text) {
  let html = '', last = 0, previous = '';
  PY_TOKENS.lastIndex = 0;
  for (let match; (match = PY_TOKENS.exec(text)) !== null;) {
    if (match[0] === '') { PY_TOKENS.lastIndex++; continue; }
    html += GUI.esc(text.slice(last, match.index));
    last = match.index + match[0].length;
    if (match[5]) {
      const word = match[5];
      const cls = previous === 'def' ? 'function' :
        previous === 'class' ? 'class' : PY_KEYWORDS.has(word) ? 'keyword' :
        PY_CONSTANTS.has(word) ? 'constant' :
        PY_BUILTINS.has(word) ? 'builtin' :
        (word === 'self' || word === 'cls') ? 'self' : '';
      html += cls ? codeSpan(cls, word) : GUI.esc(word);
      previous = word;
      continue;
    }
    html += codeSpan(match[1] ? 'comment' : match[2] ? 'string' :
      match[3] ? 'decorator' : 'number', match[0]);
    previous = '';
  }
  return html + GUI.esc(text.slice(last));
}

function highlightValue(value) {
  return value.replace(VALUE_TOKENS, (all, string, comment, constant,
    number) => string ? codeSpan('string', string) :
    comment ? codeSpan('comment', comment) :
    constant ? codeSpan('constant', constant) :
    number ? codeSpan('number', number) : GUI.esc(all));
}

function highlightConfig(text, language) {
  return text.split('\n').map(line => {
    let match;
    if (/^\s*[#;]/.test(line)) return codeSpan('comment', line);
    if (language === 'ini' && (match = /^(\s*)(\[[^\]]*\])(.*)$/.exec(line))) {
      return GUI.esc(match[1]) + codeSpan('class', match[2]) +
        highlightValue(match[3]);
    }
    match = language === 'yaml' ?
      /^(\s*(?:-\s+)?)([^\s#'"\-][^:#]*?|"[^"]*"|'[^']*')(\s*:)(?=\s|$)(.*)$/
        .exec(line) :
      /^(\s*)([^=:\s][^=:]*?)(\s*[=:])(.*)$/.exec(line);
    if (match) {
      return GUI.esc(match[1]) + codeSpan('key', match[2]) +
        GUI.esc(match[3]) + highlightValue(match[4]);
    }
    if (language === 'yaml' && (match = /^(\s*-\s+)(.*)$/.exec(line))) {
      return GUI.esc(match[1]) + highlightValue(match[2]);
    }
    return highlightValue(line);
  }).join('\n');
}

function highlightCode(text, language) {
  if (language === 'python') return highlightPython(text);
  if (language === 'yaml' || language === 'ini') {
    return highlightConfig(text, language);
  }
  return GUI.esc(text);
}

function publishCodeEditor(box, text, language) {
  const editor = box.querySelector('textarea');
  const pre = box.querySelector('pre');
  const code = pre.querySelector('code');
  const follow = () => {
    pre.scrollTop = editor.scrollTop;
    pre.scrollLeft = editor.scrollLeft;
  };
  let pending = false;
  const paint = () => {
    pending = false;
    // (the trailing newline keeps the last empty line the textarea shows)
    code.innerHTML = highlightCode(editor.value, language) + '\n';
    follow();
  };
  editor.value = text;
  paint();
  editor.addEventListener('input', () => {
    if (!pending) { pending = true; requestAnimationFrame(paint); }
  });
  editor.addEventListener('scroll', follow);
  editor.addEventListener('keydown', event => {
    // Tab indents (four spaces) instead of leaving the editor
    if (event.key !== 'Tab' || editor.readOnly || event.shiftKey) return;
    event.preventDefault();
    editor.setRangeText('    ', editor.selectionStart, editor.selectionEnd,
      'end');
    editor.dispatchEvent(new Event('input'));
  });
}

function publishDiffHtml(diff) {
  return diff.split('\n').map(line => {
    const cls = line.startsWith('+') && !line.startsWith('+++') ? 'add' :
      line.startsWith('-') && !line.startsWith('---') ? 'del' :
      line.startsWith('@@') ? 'hunk' : '';
    return `<span class="${cls}">${GUI.esc(line)}</span>`;
  }).join('\n');
}

document.getElementById('publish-dry-run').addEventListener('click',
  async event => {
    const button = event.currentTarget;
    button.disabled = true;
    const loading = document.getElementById('publish-loading');
    loading.textContent = words.publishDryRun + '…';
    loading.hidden = false;
    try {
      if (await publishPost('/api/publish-dry-run')) await loadPublish();
    } finally {
      loading.hidden = true;
      button.disabled = Boolean(publishData?.published);
    }
  });
document.getElementById('publish-apply').addEventListener('click',
  async event => {
    if (!publishData?.plan) return;
    if (!window.confirm(words.publishPublishConfirm.replace('{0}',
      publishData.checkout))) return;
    event.currentTarget.disabled = true;
    await publishPost('/api/publish-apply', {plan: publishData.plan.id});
    await loadPublish();
  });
document.getElementById('publish-undo').addEventListener('click', async () => {
  if (!window.confirm(words.publishUndoConfirm)) return;
  await publishPost('/api/publish-undo');
  await loadPublish();
});
document.getElementById('publish-verify').addEventListener('click',
  async event => {
    const button = event.currentTarget;
    button.disabled = true;
    const status = button.parentElement.querySelector('.publish-status');
    status.textContent = words.publishRunning;
    try {
      await publishPost('/api/publish-verify');
      await loadPublish();
    } finally {
      button.disabled = false;
    }
  });
document.getElementById('publish-save-texts').addEventListener('click',
  async () => {
    if (await savePublishTexts()) GUI.toast(words.publishSaveTexts, 'ok', 1500);
  });
document.querySelectorAll('#publish-panel [data-copy]').forEach(button =>
  button.addEventListener('click', () => copyPublishText(
    document.getElementById(button.dataset.copy).value, button)));
document.querySelectorAll('#publish-panel [data-copy-code]').forEach(button =>
  button.addEventListener('click', () => copyPublishText(
    document.getElementById(button.dataset.copyCode).textContent, button)));
document.querySelectorAll('#publish-panel .publish-step .publish-skip')
  .forEach(button => button.addEventListener('click', async () => {
    await publishPost('/api/publish-step', {status: 'skipped',
      step: button.closest('[data-publish-step]').dataset.publishStep});
    await loadPublish();
  }));
document.querySelectorAll('#publish-panel .publish-step .publish-mark')
  .forEach(button => button.addEventListener('click', async () => {
    await publishPost('/api/publish-step', {status: 'done',
      step: button.closest('[data-publish-step]').dataset.publishStep});
    await loadPublish();
  }));
document.getElementById('publish-assets').addEventListener('click',
  async () => {
    if (!window.confirm(words.publishAssetsConfirm.replace('{0}',
      publishData?.assets?.indir || ''))) return;
    await publishPost('/api/publish-assets');
    await loadPublish();
  });
document.getElementById('publish-finish').addEventListener('click',
  async () => {
    if (!opened || currentStage !== 'publish') return;
    if (!await saveDraftNow()) return;
    if (await publishPost('/api/transition', {revision: opened.revision,
      stage: 'publish', status: 'completed', decision: {published: true}})) {
      await refreshWorkspace();
    }
  });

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
    // where this plot is among the step's plots (previous / next cycle
    //   round, so the count says how many there really are)
    const count = document.getElementById('lb-count');
    if (count) {
      count.textContent = words.plotPosition.replace('{0}', GUI.lb.index + 1)
        .replace('{1}', GUI.lb.items.length);
      count.hidden = !item;
    }
    renderPlotLoop(item);
  };
  // the order chooser of a looped plot (filled per plot)
  const bar = document.createElement('span');
  bar.id = 'lb-loop';
  bar.className = 'lb-loop';
  bar.hidden = true;
  const head = box.querySelector('.lb-head');
  head?.insertBefore(bar, document.getElementById('lb-zoom-btn'));
  const count = document.createElement('span');
  count.id = 'lb-count';
  count.className = 'lb-count';
  count.setAttribute('aria-live', 'polite');
  head?.insertBefore(count, bar);
}

function renderPlotLoop(item) {
  // a debug plot looping over orders drew one order during the run; any
  //   other is drawn from the plot's saved inputs (api/stage-plot-loop)
  const bar = document.getElementById('lb-loop');
  if (!bar) return;
  const loop = item?.loopState;
  bar.replaceChildren();
  bar.hidden = !loop;
  if (!loop) return;
  const enabled = loop.replayable && !loop.busy;
  loop.loops.forEach((part, number) => {
    const numeric = part.labels.every(label => /^-?\d+$/.test(label));
    const label = document.createElement('label');
    label.textContent = number === 0 && numeric ? words.plotLoopOrder
      : words.plotLoopItem;
    const select = document.createElement('select');
    part.labels.forEach((text, index) => {
      const option = document.createElement('option');
      option.value = String(index);
      option.textContent = text;
      select.append(option);
    });
    select.value = String(loop.indices[number] ?? part.index);
    select.disabled = !enabled;
    select.addEventListener('change', () => {
      const indices = loop.indices.slice(0, number);
      indices.push(Number(select.value));
      showPlotLoop(item, indices);
    });
    label.append(select);
    if (number === 0) {
      const step = (direction, text) => {
        const button = document.createElement('button');
        button.type = 'button';
        button.textContent = text;
        const target = (loop.indices[0] ?? part.index) + direction;
        button.disabled = !enabled || target < 0 ||
          target >= part.labels.length;
        button.addEventListener('click', () => showPlotLoop(item, [target]));
        return button;
      };
      bar.append(step(-1, '\u2039 ' + words.plotLoopPrevious), label,
        step(1, words.plotLoopNext + ' \u203a'));
    } else {
      bar.append(label);
    }
  });
  if (!loop.replayable) {
    const note = document.createElement('span');
    note.className = 'lb-loop-note';
    note.textContent = words.plotLoopUnavailable +
      (loop.reason ? ' (' + loop.reason + ')' : '');
    bar.append(note);
  } else if (loop.busy) {
    const note = document.createElement('span');
    note.className = 'lb-loop-note';
    note.textContent = words.plotLoopDrawing;
    bar.append(note);
  }
}

function showPlotLoop(item, indices) {
  const loop = item.loopState;
  const original = loop.loops.map(part => part.index);
  const show = () => {
    if (GUI.lb.items[GUI.lb.index] === item) GUI.lbShow();
  };
  // the order the run drew
  if (indices.length === 1 && indices[0] === original[0]) {
    Object.assign(item, loop.original);
    loop.indices = original;
    show();
    return;
  }
  loop.busy = true;
  renderPlotLoop(item);
  post('/api/stage-plot-loop', {...inputs(), stage: loop.stage,
    filename: loop.file, indices}).then(data => {
    loop.indices = data.loops.map(part => part.index);
    loop.loops = loop.loops.map((part, number) => number < data.loops.length
      ? {...part, labels: data.loops[number].labels} : part);
    Object.assign(item, {url: data.image, name: data.title,
      title: data.title, path: data.loop_file.split('/').pop(),
      open: data.interactive ? () => post('/api/stage-figure', {...inputs(),
        stage: loop.stage, filename: loop.file,
        loop_file: data.loop_file}) : null});
  }).catch(error => {
    GUI.toast(error.message || words.failure, 'bad');
  }).finally(() => {
    loop.busy = false;
    show();
  });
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
      stage, filename: plot.file}) : null,
    loopState: plot.loop ? {stage, file: plot.file, loops: plot.loop.loops,
      replayable: plot.loop.replayable, reason: plot.loop.reason,
      indices: plot.loop.loops.map(part => part.index), busy: false,
      original: null} : null}));
  items.forEach(item => {
    if (item.loopState) item.loopState.original = {path: item.path,
      name: item.name, title: item.title, open: item.open};
  });
  const load = item => post('/api/stage-plot', {...inputs(), stage,
    revision: opened.revision, filename: item.path}).then(data => {
    item.url = data.image;
    if (item.loopState) item.loopState.original.url = data.image;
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
  // a chosen recipe step (even one not run yet), or the latest run
  panel.hidden = !roots.length && !result.tree_step;
  const scope = document.getElementById('stage-steps-scope');
  if (result.tree_step) {
    scope.textContent = (roots.length ? words.stepTreeOf
      : words.stepTreeNotRun).replaceAll('{0}', result.tree_step);
  } else {
    scope.textContent = (result.recipe_steps || []).length &&
      currentStage !== 'preprocess' ? words.stepTreeLatest : '';
  }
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

async function showSelectedStepTree() {
  // the step tree of the chosen recipe step (or the latest run again)
  if (!opened || !currentStage) return;
  const stage = currentStage;
  const key = selectedStepKey;
  try {
    const result = await post('/api/stage-log', {...inputs(), stage,
      revision: opened.revision, step: key});
    if (!opened || currentStage !== stage || selectedStepKey !== key) return;
    stageConsole.hidden = false;
    renderStageSteps(result);
    const panel = document.getElementById('stage-steps-panel');
    if (!panel.hidden) panel.scrollIntoView({block: 'nearest'});
  } catch (error) {
    stageMessage.textContent = error.message || words.failure;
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
    renderCheckpointChoices(result.steps || [], result.checkpoints || [],
      result.plot_entries || []);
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
      stage, revision: opened.revision, step: selectedStepKey});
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
    renderCheckpointChoices(result.steps || [], result.checkpoints || [],
      result.plot_entries || []);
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
    if (!result.running && Object.hasOwn(result, 'steps_done')) {
      // recipe steps: every required step complete is enough (optional
      //   steps never block the next stage), whatever the latest run was
      const approve = document.getElementById('approve-stage-result');
      approve.hidden = stageComplete() || !(result.steps_done &&
        result.outputs?.length && result.runfiles?.length);
      if (!approve.hidden) stageMessage.textContent = words.requiredStepsDone;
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
    if (latest.running) return;
    // recipe steps: the step states decide (see pollStageLog)
    const ready = Object.hasOwn(latest, 'steps_done') ? latest.steps_done
      : latest.returncode === 0 && !latest.failed;
    if (!ready) return;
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
  if (!step) return key;
  // a combined lamp extraction (extract_lamps) names its exposure count
  return Number.isInteger(step.files)
    ? `${step.key} (${step.recipe}, ${words.lampFiles.replace('{0}',
      step.files)})` : `${step.key} (${step.recipe})`;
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
    // the name shows the step's recipe steps in the step tree below
    const name = document.createElement('button');
    name.type = 'button'; name.className = 'processing-step-pick';
    name.textContent = stepLabel(step.key);
    name.title = words.stepTreePick;
    name.setAttribute('aria-pressed', String(step.key === selectedStepKey));
    name.addEventListener('click', () => {
      selectedStepKey = step.key === selectedStepKey ? null : step.key;
      renderProcessingSteps();
      showSelectedStepTree();
    });
    title.append(name);
    item.classList.toggle('is-selected', step.key === selectedStepKey);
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
      include.title = words.optionalStepHelp;
      include.append(box, document.createTextNode(` ${box.checked
        ? words.optionalStepAdded : words.optionalStep}`));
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

function showRunRefused(message) {
  // a run that did not start: said in the stage message and next to the
  //   step buttons (the stage message is below the activity log)
  stageMessage.textContent = message;
  document.getElementById('processing-steps-message').textContent = message;
}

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
      // run keys (a recipe name does not name e.g. THERM_REFI)
      options.include_optional = processingSteps.filter(step =>
        step.optional && options.run_keys.includes(step.key))
        .map(step => step.key);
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
  document.getElementById('processing-steps-message').textContent = '';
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
      showRunRefused(result.message || words.failure);
    }
  } catch (error) {
    stageRunning = false;
    showRunRefused(error.message || words.failure);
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