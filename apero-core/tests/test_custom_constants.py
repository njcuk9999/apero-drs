"""Tests for registering custom constants."""

import pytest

from aperocore.constants.constant_functions import Const, ConstantsDict
from aperocore.constants.constant_functions import Keyword, KeywordDict
from aperocore.constants.custom_const_classes import CustomConst as CoreCustom


class CustomConst(Const):
    def validate(self, test_value=None, quiet=False, source=None):
        return 'custom validation'


@pytest.mark.parametrize('group', [None, 'GENERAL', 'WLC.INPUTS'])
def test_addc_matches_add_and_preserves_custom_class(group):
    standard = ConstantsDict('test')
    custom = ConstantsDict('test')
    kwargs = dict(value=0.5, dtype=float, minimum=0, maximum=1,
                  source='test', user=True, active=True, group=group,
                  description='A threshold',
                  long_description='A complete threshold explanation.',
                  tex_arg=True)
    standard.add('THRESHOLD', **kwargs)
    assert custom.addc('THRESHOLD', const_class=CustomConst, **kwargs) is None

    key = 'THRESHOLD' if group is None else f'{group}.THRESHOLD'
    assert list(custom.storage) == list(standard.storage) == [key]
    assert isinstance(custom.get(key), CustomConst)
    assert vars(custom.get(key)) == vars(standard.get(key))
    assert custom.get(key).long_description == (
        'A complete threshold explanation.')
    assert custom.copy(source='copy').get(key).long_description == (
        'A complete threshold explanation.')
    assert custom.get(key).validate() == 'custom validation'


def test_addc_accepts_positional_arguments_and_failed_construction():
    constants = ConstantsDict('test')
    constants.addc('VALUE', 2, int, source='test', const_class=CustomConst)
    assert constants['VALUE'] == 2
    with pytest.raises(TypeError):
        constants.addc('VALUE', source='test', unknown=True,
                       const_class=CustomConst)
    assert constants['VALUE'] == 2
    copied = constants.copy(source='test')
    copied.addc('ANOTHER', 3, int, source='test', const_class=CustomConst)
    assert isinstance(copied.get('ANOTHER'), CustomConst)


@pytest.mark.parametrize('constant_class', [Const, Keyword, CoreCustom])
def test_onboarding_instances_are_unclassified_and_independent(constant_class):
    unclassified = constant_class('VALUE', source='test')
    assert unclassified.onboarding is None
    assert unclassified.copy(source='copy').onboarding is None

    metadata = dict(origin='raw', required_when=dict(modes=['science']))
    instance = constant_class('VALUE', source='test', onboarding=metadata)
    metadata['required_when']['modes'].append('calibration')
    assert instance.onboarding['required_when']['modes'] == ['science']

    copied = instance.copy(source='copy')
    copied.onboarding['required_when']['modes'].append('copy')
    assert instance.onboarding['required_when']['modes'] == ['science']


@pytest.mark.parametrize('registry_class', [ConstantsDict, KeywordDict])
def test_onboarding_registry_add_set_and_copy(registry_class):
    registry = registry_class('test')
    registry.add('UNCLASSIFIED', source='test')
    assert registry.get('UNCLASSIFIED').onboarding is None
    registry.set('UNCLASSIFIED', source='instrument')
    assert registry.get('UNCLASSIFIED').onboarding is None

    metadata = dict(origin='raw', required_when=dict(modes=['science']))
    registry.add('VALUE', source='test', onboarding=metadata)
    metadata['required_when']['modes'].append('caller')
    instance = registry.get('VALUE')
    assert instance.onboarding['required_when']['modes'] == ['science']
    registry.set('VALUE', source='instrument')
    assert instance.onboarding['required_when']['modes'] == ['science']

    replacement = dict(origin='derived', conditions=[dict(mode='science')])
    registry.set('VALUE', onboarding=replacement)
    replacement['conditions'][0]['mode'] = 'caller'
    assert instance.onboarding['conditions'][0]['mode'] == 'science'
    copied = registry.copy(source='copy')
    copied.get('VALUE').onboarding['conditions'][0]['mode'] = 'copy'
    assert instance.onboarding['conditions'][0]['mode'] == 'science'
    assert copied.get('UNCLASSIFIED').onboarding is None

    registry.set('VALUE', onboarding={})
    assert instance.onboarding == {}


def test_onboarding_does_not_change_validation_or_config_output():
    metadata = dict(tunable=True, required_when=dict(modes=['science']))
    plain = Const('VALUE', value=2, dtype=int, source='test')
    classified = Const('VALUE', value=2, dtype=int, source='test',
                       onboarding=metadata)
    assert plain.validate() == classified.validate() is True
    assert plain.true_value == classified.true_value == 2
    assert plain.write_line(fmt='yaml') == classified.write_line(fmt='yaml')

    plain_keywords = KeywordDict('test')
    classified_keywords = KeywordDict('test')
    plain_keywords.add('VALUE', key='VALUE', value=2, dtype=int)
    classified_keywords.add('VALUE', key='VALUE', value=2, dtype=int,
                            onboarding=metadata)
    plain_keyword = plain_keywords.get('VALUE')
    classified_keyword = classified_keywords.get('VALUE')
    assert plain_keyword.validate() == classified_keyword.validate() is True
    assert plain_keyword.true_value == classified_keyword.true_value
    assert plain_keyword.write_line(fmt='yaml') == (
        classified_keyword.write_line(fmt='yaml'))


def test_legacy_custom_constructor_remains_compatible():
    class LegacyConst(Const):
        def __init__(self, name, value=None, source=None):
            super().__init__(name, value=value, source=source)

    registry = ConstantsDict('test')
    registry.addc('VALUE', value=2, source='test', const_class=LegacyConst)
    registry.set('VALUE', onboarding=dict(tunable=True))
    copied = registry.copy(source='copy')
    assert copied.get('VALUE').onboarding == dict(tunable=True)
    assert registry.get('VALUE').value == 2


def test_registry_copy_isolates_custom_subclass_metadata():
    registry = ConstantsDict('test')
    metadata = dict(required_when=dict(modes=['science']))
    registry.addc('VALUE', source='test', onboarding=metadata,
                  const_class=CoreCustom)
    copied = registry.copy(source='copy')
    copied.get('VALUE').onboarding['required_when']['modes'].append('copy')
    assert registry.get('VALUE').onboarding['required_when']['modes'] == [
        'science']
