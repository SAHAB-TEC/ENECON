from odoo import api, fields, models, _
from odoo.exceptions import UserError


class ReportCommercialInvoice(models.AbstractModel):
    _name = "report.rgb_commercial_invoice_pdf.commercial_invoice_document"
    _description = "ENECON Bilingual Commercial Invoice"

    @api.model
    def _get_report_values(self, docids, data=None):
        moves = self.env["account.move"].browse(docids).exists()
        lyd = self.env.ref("base.LYD", raise_if_not_found=False)
        usd = self.env.ref("base.USD", raise_if_not_found=False)
        rows = {}
        for move in moves:
            if move.move_type == "entry":
                raise UserError(_("Commercial Invoice PDF is available only for invoices and bills."))
            currency = move.currency_id or move.company_id.currency_id
            date = move.invoice_date or move.date or fields.Date.context_today(self)
            contract = move.contract_id
            invoice_total = move.amount_total or 0.0
            contract_total = move.commercial_contract_value_override or 0.0
            if contract and contract.contract_value_currency:
                contract_total = contract.contract_value_currency
                contract_currency = contract._get_invoice_currency()
                if contract_currency and currency and contract_currency != currency:
                    contract_total = contract_currency._convert(
                        contract_total, currency, move.company_id, date
                    )
            contract_mobilization = move.commercial_contract_mobilization or 0.0
            period_mobilization = move.commercial_period_mobilization or 0.0
            if contract_total and contract_mobilization > contract_total + 0.001:
                raise UserError(_("Contract mobilization cannot exceed contract value on invoice %s.") % move.display_name)
            if period_mobilization > invoice_total + 0.001:
                raise UserError(_("Period mobilization cannot exceed invoice total on invoice %s.") % move.display_name)
            if contract_mobilization < 0 or period_mobilization < 0:
                raise UserError(_("Mobilization amounts must not be negative."))

            if lyd and currency and currency != lyd:
                total_lyd = currency._convert(invoice_total, lyd, move.company_id, date)
            else:
                total_lyd = invoice_total
            lyd_share = move.commercial_lyd_percentage
            usd_share = 100.0 - lyd_share
            amount_lyd = total_lyd * lyd_share / 100.0

            if lyd and usd:
                automatic_rate = usd._convert(1.0, lyd, move.company_id, date)
            else:
                automatic_rate = 0.0
            manual_rate = move.contract_manual_exchange_rate or 0.0
            # Contract manual rate is LYD per invoice currency, not
            # necessarily LYD per USD. It is usable here only for USD invoices.
            rate = (move.commercial_usd_exchange_rate or (manual_rate if currency == usd and manual_rate else automatic_rate))
            if rate <= 0 and usd_share:
                raise UserError(_("A valid LYD per USD exchange rate is required for invoice %s.") % move.display_name)
            amount_usd = total_lyd * usd_share / 100.0 / rate if rate else 0.0

            bank = move.partner_bank_id
            bank_name = bank.bank_id.name if bank and bank.bank_id else ""
            holder = (bank.acc_holder_name or move.company_id.name) if bank else move.company_id.name
            rows[move.id] = {
                "date": move.invoice_date or move.date,
                "reference": move.commercial_reference or move.name or "",
                "recipient": move.partner_id.name or "",
                "project": move.commercial_project_name or "",
                "project_no": move.commercial_project_number or "",
                "contract_no": move.contract_code or "",
                "contract_total": contract_total,
                "contract_mobilization": contract_mobilization,
                "contract_construction": max(contract_total - contract_mobilization, 0.0),
                "period_total": invoice_total,
                "period_mobilization": period_mobilization,
                "period_construction": max(invoice_total - period_mobilization, 0.0),
                "lyd_share": lyd_share,
                "usd_share": usd_share,
                "amount_lyd": amount_lyd,
                "amount_usd": amount_usd,
                "rate": rate,
                "lyd_words_en": lyd.amount_to_text(amount_lyd) if lyd else "",
                "lyd_words_ar": lyd.with_context(lang="ar_001").amount_to_text(amount_lyd) if lyd else "",
                "usd_words_en": usd.amount_to_text(amount_usd) if usd else "",
                "usd_words_ar": usd.with_context(lang="ar_001").amount_to_text(amount_usd) if usd else "",
                "bank_holder": holder,
                "bank_name": bank_name,
                "bank_account": bank.acc_number if bank else "",
                "bank_iban": bank.acc_number if bank else "",
                "bank_swift": bank.bank_bic if bank else "",
                "money_currency": currency.name if currency else "",
                "money_symbol": currency.symbol if currency else "",
            }
        return {"doc_ids": moves.ids, "doc_model": "account.move", "docs": moves, "commercial_values": rows}