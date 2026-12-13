/** @odoo-module **/
import { Component, xml } from '@odoo/owl';
import { registry } from '@web/core/registry';
import { _t } from '@web/core/l10n/translation';
import { standardFieldProps } from '@web/views/fields/standard_field_props';
import { formatFloat } from '@web/views/fields/formatters';

class DefinedEvidenceNumber extends Component {
    static props = { ...standardFieldProps, definedField: String };
    static template = xml`<span t-att-title="title" t-out="displayValue"/>`;
    get title() {
        return this.props.record.data[this.props.definedField] ? '' :
            _t('Comparable operating hours or a matching standard are unavailable.');
    }
    get displayValue() {
        return this.props.record.data[this.props.definedField] ?
            formatFloat(this.props.record.data[this.props.name], { digits: [16, 2] }) : '—';
    }
}
registry.category('fields').add('equipment_defined_number', {
    component: DefinedEvidenceNumber, supportedTypes: ['float'],
    extractProps: ({ options }) => ({ definedField: options.defined_field }),
});
