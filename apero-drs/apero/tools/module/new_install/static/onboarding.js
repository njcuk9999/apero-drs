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
  fieldTip.innerHTML = `<span class="pt-key">${GUI.esc(
    element.dataset.helpKey)}</span>` +
    (element.dataset.helpHtml || GUI.esc(text.slice(0, 420))) +
    (text.length > 420 ? '<span class="pt-meta">...</span>' : '');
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
    showTopPanel('docs');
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
const stageEvidence = document.getElementById('stage-evidence');
const stageMessage = document.getElementById('stage-message');
const stagePlan = document.getElementById('stage-plan');
const stageLog = document.getElementById('stage-log');
const stageConsole = document.getElementById('stage-console');
const stagePlots = document.getElementById('stage-plots');
const runStageButton = document.getElementById('run-stage');
let logTimer = null;
const executionStages = new Set(['detector_static', 'preprocess',
  'ref_pre_wave', 'night_pre_wave', 'extract_lamps',
  'ref_post_wave', 'night_post_wave']);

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
        const hkeys = [...row.querySelectorAll('.file-hkey-row')].map(rule => ({
          keyword: rule.querySelector('[data-apero-key]').value,
          header_key: rule.querySelector('[data-header-key]').value,
          value: parseHeaderValues(
            rule.querySelector('[data-header-value]').value)
        })).filter(rule => rule.keyword && rule.header_key);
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

function configurationTip(item, group) {
  const details = [item.description || item.short_description || ''];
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
  if (item.long_description && item.long_description !== item.description) {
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
  const holder = document.createElement('div');
  holder.className = 'configuration-hkeys';
  const rules = document.createElement('div');
  const availableKeywords = fileKeywordChoices();
  const datalist = document.createElement('datalist');
  datalist.id = `header-card-options-${Math.random().toString(36).slice(2)}`;
  headerIndexCards.forEach(card => {
    const option = document.createElement('option');
    option.value = card.name;
    option.label = card.comments.join('; ');
    datalist.append(option);
  });
  holder.append(datalist);
  const headings = document.createElement('div');
  headings.className = 'file-hkey-headings';
  [words.aperoKeyword, words.fitsHeaderCard, words.acceptedCardValue]
    .forEach(text => {
      const heading = document.createElement('small');
      heading.textContent = text; headings.append(heading);
    });
  rules.append(headings);
  const addRule = rule => {
    const row = document.createElement('div');
    row.className = 'file-hkey-row';
    const keyword = document.createElement('select');
    keyword.dataset.aperoKey = '1';
    availableKeywords.forEach(item => {
      const option = document.createElement('option');
      option.value = item.display_name || item.name;
      option.textContent = option.value;
      option.selected = option.value === rule.keyword;
      keyword.append(option);
    });
    if (rule.keyword && ![...keyword.options].some(option =>
        option.value === rule.keyword)) {
      const option = document.createElement('option');
      option.value = rule.keyword;
      option.textContent = rule.keyword;
      option.selected = true;
      keyword.append(option);
    }
    const card = document.createElement('input');
    card.type = 'search';
    card.setAttribute('list', datalist.id);
    card.dataset.headerKey = '1';
    card.value = rule.header_key || '';
    card.placeholder = words.searchHeaderCard;
    keyword.addEventListener('change', () => {
      const selected = availableKeywords.find(item =>
        (item.display_name || item.name) === keyword.value);
      if (selected?.value) card.value = selected.value;
    });
    const accepted = document.createElement('input');
    accepted.type = 'text';
    accepted.dataset.headerValue = '1';
    accepted.value = Array.isArray(rule.value) ? JSON.stringify(rule.value) :
      rule.value ?? '';
    accepted.placeholder = words.acceptedCardValue;
    accepted.title = words.acceptedValuesHint;
    const remove = document.createElement('button');
    remove.type = 'button';
    remove.textContent = '\u00d7';
    remove.title = words.remove;
    remove.addEventListener('click', () => {
      row.remove(); scheduleDraftSave();
    });
    const aperoLabel = document.createElement('small');
    aperoLabel.textContent = words.aperoKeyword;
    const cardLabel = document.createElement('small');
    cardLabel.textContent = words.fitsHeaderCard;
    const valueLabel = document.createElement('small');
    valueLabel.textContent = words.acceptedCardValue;
    [keyword, card, accepted].forEach(field =>
      field.addEventListener('change', () => {
        if (field === card) syncFileKeywordCard(keyword.value, card.value);
        scheduleDraftSave(); updateConfigurationApproval();
      }));
    row.append(aperoLabel, cardLabel, valueLabel,
      keyword, card, accepted, remove);
    rules.append(row);
  };
  const savedRules = previous.hkeys ?? item.hkeys ?? [];
  savedRules.forEach(addRule);
  const add = document.createElement('button');
  add.type = 'button';
  add.textContent = '+ ' + words.addHeaderRule;
  add.addEventListener('click', () => {
    addRule({keyword: availableKeywords[0]?.display_name || '',
      header_key: '', value: ''});
    scheduleDraftSave();
  });
  holder.append(rules, add);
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
  document.querySelectorAll('.file-hkey-row').forEach(row => {
    const keyword = row.querySelector('[data-apero-key]');
    const card = row.querySelector('[data-header-key]');
    if (keyword?.value === keywordName && card) card.value = cardName;
  });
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
      filterConfigurationRows();
    });
    return button;
  }));
  const completed = visibleSteps.find(step => step.id === 'configuration');
  const saved = draftItems || completed?.decision?.items ||
    opened?.uiDraft?.configuration_items || {};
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
    [words.aperoName, words.definitionValue, words.keepDefinition,
      words.completed].forEach(text => {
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
      row.definitionEdits = {...previous};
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
      name.dataset.helpKey = item.display_name || item.name;
      name.dataset.help = configurationTip(item, key);
      if (item.tooltip_html) name.dataset.helpHtml = item.tooltip_html;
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
        content.textContent = previous.description ?? item.description ?? '';
        if (key === 'recipes') {
          const inputs = document.createElement('p');
          inputs.textContent = `DPRTYPE: ${(item.input_dprtypes || []).join(', ')}`;
          if (item.missing_dprtypes?.length) {
            inputs.className = 'configuration-warning';
            inputs.textContent += ` (${words.unavailable}: ${item.missing_dprtypes.join(', ')})`;
          }
          content.append(inputs);
        }
        if (key === 'sequences') {
          const recipes = document.createElement('span');
          recipes.className = 'configuration-recipes';
          const excluded = new Set((saved.recipes || []).filter(row =>
            row.included === false).map(row => result.review.recipes.find(
              recipe => recipe.name === row.name)?.shortname));
          recipes.textContent = (previous.recipes ?? item.recipes ?? []).filter(name =>
            !excluded.has(name)).join(', ');
          content.append(recipes);
        }
      }
      if (key === 'recipes') {
        const shortname = document.createElement('p');
        shortname.dataset.helpKey = words.recipeShortname;
        shortname.dataset.help = words.shortnameHelp;
        shortname.textContent = `${words.recipeShortname}: ${previous.shortname ?? item.shortname ?? ''}`;
        content.prepend(shortname);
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
      row.append(name, content, include, status);
      return row;
    });
    details.append(summary, headings, ...rows);
    return details;
  }));
  document.getElementById('configuration-review').hidden = false;
  updateConfigurationApproval();
  suppressDraftSave = false;
}

document.getElementById('show-reviewed-definitions').addEventListener('change', event => {
  showReviewedDefinitions = event.target.checked; filterConfigurationRows();
});
document.getElementById('show-removed-definitions').addEventListener('change', event => {
  showRemovedDefinitions = event.target.checked; filterConfigurationRows();
});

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
  fields.forEach(field => {
    const label = document.createElement('label'); label.textContent = field;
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
      choose.textContent = words.enterValue;
      choose.addEventListener('click', () => openHeaderPicker(card => {
        input.value = card.name;
      }));
      label.append(choose);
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
  GUI.dialog({id: 'add-definition-dialog', title: item ? words.editDefinition : words.addDefinition,
    body: '<div id="definition-form-holder"></div><p id="definition-error"></p>',
    wide: true, buttons: [{label: words.add, cls: 'primary', onclick: async close => {
      try {
        const values = {};
        controls.forEach((input, field) => {
          if (field === 'recipes') {
            values[field] = [...input.querySelectorAll('input:checked')]
              .map(check => check.value);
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
  const holder = document.createElement('div');
  holder.className = 'definition-hkeys';
  const rows = document.createElement('div');
  const keywordOptions = fileKeywordChoices();
  const datalist = document.createElement('datalist');
  datalist.id = `new-hkey-options-${Math.random().toString(36).slice(2)}`;
  headerIndexCards.forEach(card => {
    const option = document.createElement('option'); option.value = card.name;
    option.label = card.comments.join('; '); datalist.append(option);
  });
  holder.append(datalist);
  const headings = document.createElement('div');
  headings.className = 'file-hkey-headings';
  [words.aperoKeyword, words.fitsHeaderCard, words.acceptedCardValue]
    .forEach(text => {
      const heading = document.createElement('small');
      heading.textContent = text; headings.append(heading);
    });
  rows.append(headings);
  holder.readValue = () => [...rows.querySelectorAll('.file-hkey-row')].map(row => ({
    keyword: row.querySelector('[data-apero-key]').value,
    header_key: row.querySelector('[data-header-key]').value,
    value: parseHeaderValues(row.querySelector('[data-header-value]').value)
  })).filter(row => row.keyword && row.header_key);
  const addRow = (rule = {}) => {
    const row = document.createElement('div'); row.className = 'file-hkey-row';
    const keyword = document.createElement('select');
    keyword.dataset.aperoKey = '1';
    keywordOptions.forEach(item => {
      const option = document.createElement('option');
      option.value = item.display_name; option.textContent = item.display_name;
      keyword.append(option);
    });
    const card = document.createElement('input'); card.type = 'search';
    card.dataset.headerKey = '1'; card.setAttribute('list', datalist.id);
    card.placeholder = words.searchHeaderCard;
    keyword.value = rule.keyword || keyword.value;
    card.value = rule.header_key || '';
    keyword.addEventListener('change', () => {
      const selected = keywordOptions.find(item => item.display_name === keyword.value);
      if (selected?.value) card.value = selected.value;
    });
    const value = document.createElement('input'); value.type = 'text';
    value.dataset.headerValue = '1'; value.placeholder = words.acceptedCardValue;
    value.value = Array.isArray(rule.value) ? JSON.stringify(rule.value) : rule.value ?? '';
    value.title = words.acceptedValuesHint;
    const remove = document.createElement('button'); remove.type = 'button';
    remove.textContent = '\u00d7'; remove.title = words.remove;
    remove.addEventListener('click', () => row.remove());
    row.append(keyword, card, value, remove); rows.append(row);
  };
  const add = document.createElement('button'); add.type = 'button';
  add.textContent = '+ ' + words.addHeaderRule;
  add.addEventListener('click', () => addRow());
  holder.append(rows, add);
  if (existing?.length) existing.forEach(addRow); else addRow();
  return holder;
}

function definitionRecipePicker(selected = [], useShortnames = false, original = []) {
  const holder = document.createElement('div');
  const search = document.createElement('input'); search.type = 'search';
  search.placeholder = words.searchRecipes;
  const choices = document.createElement('div');
  choices.className = 'sequence-recipe-choices';
  (configurationData.review.recipes || []).forEach(recipe => {
    const label = document.createElement('label');
    const checkbox = document.createElement('input'); checkbox.type = 'checkbox';
    checkbox.value = useShortnames ? recipe.shortname : recipe.variable;
    checkbox.checked = selected.includes(checkbox.value);
    label.append(checkbox, document.createTextNode(
      `${recipe.shortname}  ${recipe.description || ''}`));
    choices.append(label);
  });
  const known = new Set([...choices.querySelectorAll('input')].map(input => input.value));
  [...new Set([...original, ...selected])].filter(name => !known.has(name)).forEach(name => {
    const label = document.createElement('label');
    const checkbox = document.createElement('input'); checkbox.type = 'checkbox';
    checkbox.value = name; checkbox.checked = selected.includes(name);
    label.append(checkbox, document.createTextNode(name)); choices.append(label);
  });
  search.addEventListener('input', () => {
    const query = search.value.toLowerCase();
    choices.querySelectorAll('label').forEach(label => {
      label.hidden = !label.textContent.toLowerCase().includes(query);
    });
  });
  holder.readValue = () => [...choices.querySelectorAll('input:checked')]
    .map(input => input.value);
  holder.append(search, choices);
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
  document.getElementById('revalidate-stage').hidden = true;
  document.getElementById('prepare-stage').hidden = complete ||
    executionStages.has(step.id);
  const detectorSettings = document.getElementById('detector-settings');
  if (detectorSettings) {
    detectorSettings.hidden = step.id !== 'detector_static';
  }
  document.getElementById('complete-stage').hidden = complete;
  document.getElementById('skip-stage').hidden = complete;
  document.getElementById('advanced-stage').hidden = complete;
  if (step.id === 'detector_static') {
    document.getElementById('advanced-stage').hidden = true;
    runStageButton.disabled = !detectorSettings.children.length;
  }
  const stageLoading = document.getElementById('stage-loading');
  stageLoading.hidden = step.id !== 'detector_static' || complete ||
    Boolean(detectorSettings.children.length) || !detectorSetupPending;
  stageLoading.setAttribute('aria-busy',
    String(stageLoading.hidden === false));
  document.getElementById('approve-stage-result').hidden = true;
  document.getElementById('stage-activity').open = false;
  runStageButton.hidden = complete || !executionStages.has(step.id);
  document.getElementById('next-stage').hidden = !complete;
  stageMessage.textContent = '';
  stagePlan.hidden = true;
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
  if (step.id === 'detector_static' && !complete &&
      !detectorSettings.children.length && !detectorSetupPending) {
    setTimeout(() => {
      if (opened && currentStage === 'detector_static' &&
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
    const message = response.status === 409
      ? words.staleWorkspace || result.error || words.changed
      : result.error || words.failure;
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
document.querySelectorAll('[data-doc-link]').forEach(link =>
  link.addEventListener('click', () => {
    showTopPanel('docs');
    topTabs.forEach(tab => tab.classList.toggle('active',
      tab.dataset.topTab === 'docs'));
    document.getElementById(`doc-${link.dataset.docLink}`)
      .scrollIntoView({behavior: 'smooth', block: 'start'});
  }));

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
  return {
    current_stage: currentStage,
    selected_headers: selectedHeaderNames.slice(),
    header_modes: {...selectedHeaderModes},
    classifications,
    cards: selectedCards(),
    configuration_items: configurationItems()
  };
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

async function saveDraftNow() {
  if (!opened || suppressDraftSave) return true;
  clearTimeout(draftTimer);
  try {
    if (draftSavePromise) await draftSavePromise;
    const state = currentDraft();
    draftSavePromise = post('/api/draft', {...inputs(), ...opened, state});
    const result = await draftSavePromise;
    opened = {...opened, revision: result.revision, uiDraft: state};
    return true;
  } catch (error) {
    if (error.status === 409) {
      document.getElementById('workspace-state').textContent = words.changed;
    }
    showError(error.status === 409
      ? words.staleWorkspace || error.message || words.changed
      : error.message || words.failure,
      words.draftNotSaved);
    return false;
  } finally {
    draftSavePromise = null;
  }
}

function scheduleDraftSave() {
  if (!opened || suppressDraftSave) return;
  clearTimeout(draftTimer);
  draftTimer = setTimeout(saveDraftNow, 500);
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
    const title = document.createElement('span');
    title.textContent = key;
    title.dataset.helpKey = key;
    title.dataset.help = config.parameter_info?.[key]?.description || key;
    const input = document.createElement('input');
    input.type = 'number'; input.step = key === 'flat_bin_size' ? '1' : 'any';
    input.value = value;
    const info = config.parameter_info?.[key] || {};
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

document.getElementById('prepare-stage').addEventListener('click', async () => {
  if (!opened || !currentStage) return;
  const selectedStage = currentStage;
  const selectedWorkspace = opened.workspace_id;
  if (selectedStage === 'detector_static') {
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
    options = selectedStage === 'detector_static' ? {} :
      JSON.parse(stageEvidence.value || '{}');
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
    const prepared = await post('/api/prepare', {
      ...inputs(), revision: opened.revision, stage: currentStage, options});
    if (!opened || opened.workspace_id !== selectedWorkspace ||
      currentStage !== selectedStage) return;
    if (Number.isInteger(prepared.revision)) opened.revision = prepared.revision;
    if (currentStage === 'detector_static') {
      renderDetectorSettings(prepared.result.static_config);
      stageEvidence.value = JSON.stringify({static_config:
        prepared.result.static_config, approved: false, outputs: [],
        runfiles: []}, null, 2);
      stageMessage.textContent = prepared.result.command ||
        prepared.result.display;
    } else if (currentStage === 'raw') {
      const records = prepared.result.snapshot.observations.records;
      const classifications = {};
      for (const record of records) {
        const card = record.cards.find(item => item.name === 'DPRTYPE');
        classifications[record.path] = card && Object.hasOwn(card, 'value')
          ? card.value : '';
      }
      stageEvidence.value = JSON.stringify({approved: false,
        classifications}, null, 2);
    } else if (currentStage === 'configuration') {
      const discovered = prepared.result;
      stageEvidence.value = JSON.stringify({approved: false,
        reviewed: []}, null, 2);
      const counts = [discovered.recipes.length,
        discovered.sequences.ref_seq.length,
        discovered.sequences.calib_seq.length, discovered.constants.length,
        discovered.keywords.length];
      stageMessage.textContent = counts.reduce((text, count, index) =>
        text.replace(`{${index}}`, count), words.discoverySummary);
    } else if (prepared.result && Array.isArray(prepared.result.recipes)) {
      stagePlan.hidden = false;
      stagePlan.textContent = JSON.stringify(prepared.result, null, 2);
      stageEvidence.value = JSON.stringify({approved: false,
        outputs: [], runfiles: []}, null, 2);
    }
    await refreshWorkspace();
  } catch (error) {
    if (error.status === 409) {
      stageMessage.textContent = showError(
        words.workspaceVersion || words.staleWorkspace ||
        error.message || words.changed,
        words.errorTitle);
    } else if (error.status) {
      stageMessage.textContent = showError(
        error.message || words.failure, words.errorTitle);
    } else {
      stageMessage.textContent = showError(
        words.serverUnavailable || error.message || words.failure,
        words.errorTitle);
    }
  } finally {
    if (selectedStage === 'detector_static') {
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

async function pollStageLog() {
  if (!opened || !currentStage) return;
  try {
    const result = await post('/api/stage-log', {...inputs(),
      stage: currentStage, revision: opened.revision});
    if (Number.isInteger(result.revision)) opened.revision = result.revision;
    stageConsole.hidden = false;
    stageLog.innerHTML = GUI.ansiLinesHtml(result.lines || []);
    const plots = result.plots || [];
    for (const filename of plots.slice(-6)) {
      const plotted = await post('/api/stage-plot', {...inputs(),
        stage: currentStage, revision: opened.revision, filename});
      let image = [...stagePlots.querySelectorAll('img')].find(item =>
        item.dataset.plot === filename);
      if (!image) {
        image = document.createElement('img');
        image.addEventListener('click', () => {
          GUI.dialog({title: filename, wide: true,
            body: '<div id="stage-interactive-figure"></div>',
            onclose: () => GUI.mpl.close('onboarding'),
            buttons: [{label: words.done}]});
          const holder = document.getElementById('stage-interactive-figure');
          GUI.mpl.show({owner: 'onboarding', holder, name: filename,
            open: () => post('/api/stage-figure', {...inputs(),
              stage: currentStage, filename}),
            fit: fig => GUI.mpl.fitTo(fig, holder.clientWidth,
              Math.min(700, window.innerHeight - 160)),
            onfail: () => {
              holder.innerHTML = `<img style="width:100%" src="${image.src}" alt="${GUI.esc(filename)}">`;
            }});
        });
        stagePlots.append(image);
      }
      image.dataset.plot = filename; image.src = plotted.image;
      image.alt = filename; image.loading = 'lazy';
    }
    if (result.running) {
      logTimer = setTimeout(pollStageLog, 1000);
    } else if (Object.hasOwn(result, 'returncode')) {
      stageMessage.textContent = result.returncode === 0
        ? 'Stage command completed. Review plots and approve the result.'
        : `Stage command exited ${result.returncode}.`;
      if (result.returncode === 0) {
        stageEvidence.value = JSON.stringify({approved: true,
          outputs: result.outputs || [], runfiles: result.runfiles || []},
          null, 2);
        document.getElementById('approve-stage-result').hidden =
          !(result.outputs?.length && result.runfiles?.length);
      }
    }
  } catch (error) {
    stageMessage.textContent = error.message || words.failure;
  }
}

document.getElementById('approve-stage-result').addEventListener('click', async () => {
  if (!opened || !currentStage) return;
  const stage = currentStage;
  try {
    const latest = await post('/api/stage-log', {...inputs(), stage});
    opened.revision = latest.revision;
    if (latest.running || latest.returncode !== 0) return;
    await post('/api/transition', {...inputs(), revision: opened.revision,
      stage, status: 'completed', decision: {approved: true,
        outputs: latest.outputs || [], runfiles: latest.runfiles || []}});
    document.getElementById('approve-stage-result').hidden = true;
    await refreshWorkspace();
    nextStage();
  } catch (error) { stageMessage.textContent = error.message || words.failure; }
});

runStageButton.addEventListener('click', async () => {
  if (!opened || !currentStage || !executionStages.has(currentStage)) return;
  let options;
  try {
    const value = JSON.parse(stageEvidence.value || '{}');
    options = {include_optional: value.include_optional || []};
    if (currentStage === 'detector_static') {
      options.static_config = detectorOptions();
    }
  } catch (error) {
    stageMessage.textContent = words.changed;
    return;
  }
  runStageButton.disabled = true;
  stageMessage.textContent = '';
  try {
    const result = await post('/api/run-stage', {...inputs(),
      revision: opened.revision, stage: currentStage, options});
    if (Number.isInteger(result.revision)) opened.revision = result.revision;
    if (result.started) {
      stageMessage.textContent = result.command || result.message;
      await pollStageLog();
    } else {
      stageMessage.textContent = result.message || words.failure;
    }
  } catch (error) {
    stageMessage.textContent = error.message || words.failure;
  } finally {
    if (currentStage === 'detector_static') updateDetectorRun();
    else runStageButton.disabled = false;
  }
});

document.getElementById('revalidate-stage').addEventListener('click', async () => {
  if (!opened || currentStage !== 'raw') return;
  try {
    const result = await post('/api/revalidate', {...inputs(),
      revision: opened.revision});
    stageMessage.textContent = result.equal ? words.completed : words.stale;
  } catch (error) {
    stageMessage.textContent = error.message || words.failure;
  }
});

document.getElementById('complete-stage').addEventListener('click', async () => {
  if (!opened || !currentStage) return;
  let decision;
  try {
    decision = JSON.parse(stageEvidence.value || '{}');
  } catch (error) {
    stageMessage.textContent = words.changed;
    return;
  }
  if (!Object.keys(decision).length) {
    stageMessage.textContent = words.changed;
    return;
  }
  try {
    await post('/api/transition', {...inputs(), revision: opened.revision,
      stage: currentStage, status: 'completed', decision});
    await refreshWorkspace();
  } catch (error) {
    stageMessage.textContent = error.message || words.failure;
  }
});

document.getElementById('skip-stage').addEventListener('click', async () => {
  if (!opened || !currentStage) return;
  let reason;
  try {
    const decision = JSON.parse(stageEvidence.value || '{}');
    reason = decision.reason;
  } catch (error) {
    reason = null;
  }
  if (typeof reason !== 'string' || !reason.trim()) {
    stageMessage.textContent = words.changed;
    return;
  }
  try {
    await post('/api/transition', {...inputs(), revision: opened.revision,
      stage: currentStage, status: 'skipped', decision: {reason}});
    await refreshWorkspace();
  } catch (error) {
    stageMessage.textContent = error.message || words.failure;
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