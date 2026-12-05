from odoo import api, fields, models, _
from odoo.exceptions import UserError


class ReportCommercialInvoice(models.AbstractModel):
    _name = "report.rgb_commercial_invoice_pdf.commercial_invoice_document"
    _description = "ENECON Bilingual Commercial Invoice"

    @staticmethod
    def _line_labels(line):
        """The source invoice/contract description is authoritative, not a fixed category."""
        description = (line.name or "").strip()
        product = line.product_id
        if not product:
            return description, description
        english_product = (product.with_context(lang="en_US").name or "").strip()
        arabic_product = (product.with_context(lang="ar_001").name or "").strip()
        english = description or english_product
        # Only translate the Arabic caption when the description is just the product
        # name; preserve customized invoice-line descriptions on both sides.
        if description and description not in (english_product, arabic_product):
            arabic = description
        else:
            arabic = arabic_product or description
        return english, arabic

    @staticmethod
    def _is_iban(number):
        number = (number or "").replace(" ", "").upper()
        return len(number) >= 15 and len(number) <= 34 and number[:2].isalpha() and number[2:4].isdigit()

    def _to_lyd(self, amount, currency, move, lyd, usd, date, override_rate=0.0):
        if not lyd:
            raise UserError(_("The Libyan dinar (LYD) currency is required for the commercial invoice."))
        if not currency or currency == lyd:
            return amount
        if override_rate and currency == usd:
            return amount * override_rate
        return currency._convert(amount, lyd, move.company_id, date)

    @staticmethod
    def _project_labels(move, contract):
        """Use explicit relations only; no guessed analytic-account match."""
        project = (
            (contract.construction_project_id if contract else False)
            or move.commercial_project_id
        )
        if project:
            project_en = project.with_context(lang="en_US").name or project.name or ""
            project_ar = project.with_context(lang="ar_001").name or project.name or ""
            project_reference = (
                project.reference if project.reference not in ("New", "/") else ""
            ) or ""
        else:
            project_en = move.commercial_project_name or ""
            project_ar = project_en
            project_reference = move.commercial_project_number or ""

        price_list = (
            contract.price_list_id.name
            if contract and contract.price_list_id else ""
        )
        return project_en, project_ar, project_reference, price_list

    @staticmethod
    def _get_signatory(move):
        """A manually selected signer is distinct from the actual posting user."""
        if move.state != "posted":
            return {"name": "", "title": "", "label": "", "label_ar": ""}
        signer = move.commercial_signatory_user_id or move.commercial_posted_by_id
        if not signer:
            return {"name": "", "title": "", "label": "", "label_ar": ""}
        authorized = bool(move.commercial_signatory_user_id)
        title = signer.job_title if "job_title" in signer._fields else ""
        return {
            "name": signer.name or "",
            "title": title or "",
            "label": "Authorized Signatory" if authorized else "Posted by",
            "label_ar": "الموقّع المعتمد" if authorized else "تم ترحيل الفاتورة بواسطة",
        }

    @api.model
    def _get_report_values(self, docids, data=None):
        moves = self.env["account.move"].browse(docids).exists()
        lyd = self.env.ref("base.LYD", raise_if_not_found=False)
        usd = self.env.ref("base.USD", raise_if_not_found=False)
        rows = {}
        for move in moves:
            if move.move_type not in ("out_invoice", "in_invoice", "out_refund", "in_refund"):
                raise UserError(_("Commercial Invoice PDF can only print invoices and credit notes."))

            invoice_currency = move.currency_id or move.company_id.currency_id
            date = move.invoice_date or move.date or fields.Date.context_today(self)
            contract = move.contract_id
            # Prefer the configured invoice currency split when it is LYD/USD.
            # The workbook is specifically a LYD/USD payment statement; refusing
            # other split currencies is safer than misrepresenting them.
            splits = move.currency_split_ids
            if splits:
                other = splits.filtered(lambda s: s.currency_id not in (lyd, usd))
                if other:
                    raise UserError(_(
                        "Commercial Invoice PDF currently supports LYD and USD payment "
                        "splits only. Invoice %s includes another split currency."
                    ) % move.display_name)
                lyd_split = splits.filtered(lambda s: s.currency_id == lyd)[:1]
                usd_split = splits.filtered(lambda s: s.currency_id == usd)[:1]
                lyd_share = lyd_split.percentage if lyd_split else 0.0
                usd_share = usd_split.percentage if usd_split else 0.0
            else:
                lyd_share = move.commercial_lyd_percentage
                usd_share = 100.0 - lyd_share
                usd_split = False

            # Contract manual rate is LYD per invoice currency, and therefore
            # only represents LYD/USD when the invoice itself is in USD.
            manual_invoice_rate = (
                move.contract_manual_exchange_rate
                if invoice_currency == usd else 0.0
            )
            split_rate = usd_split.exchange_rate if usd_split else 0.0
            report_rate = (
                move.commercial_usd_exchange_rate
                or manual_invoice_rate
                or split_rate
                or 0.0
            )
            rate_for_invoice = report_rate if invoice_currency == usd else 0.0

            contract_total = None
            contract_lines = []
            if contract:
                contract_currency = contract.currency_id or invoice_currency
                contract_override = (
                    contract.exchange_rate
                    if contract_currency == usd and contract.exchange_rate
                    else 0.0
                )
                if contract.contract_value_currency:
                    contract_total = self._to_lyd(
                        contract.contract_value_currency, contract_currency,
                        move, lyd, usd, date, contract_override
                    )
                for line in contract.contract_line_ids.sorted(lambda l: (l.sequence, l.id)):
                    labels = self._line_labels(line)
                    line_currency = line.currency_id or contract.invoice_currency_id or contract.currency_id
                    manual_rate = (
                        contract.invoice_exchange_rate
                        if line_currency == usd and contract.invoice_exchange_rate
                        else (contract.exchange_rate if line_currency == usd else 0.0)
                    )
                    contract_lines.append({
                        "en": labels[0], "ar": labels[1],
                        "amount": self._to_lyd(
                            line.price_subtotal, line_currency, move, lyd,
                            usd, date, manual_rate
                        ),
                    })
            elif move.commercial_contract_value_override:
                contract_total = self._to_lyd(
                    move.commercial_contract_value_override, invoice_currency,
                    move, lyd, usd, date, rate_for_invoice
                )

            period_lines = []
            for line in move.invoice_line_ids.sorted(lambda l: (l.sequence, l.id)):
                if line.display_type != "product":
                    continue
                en, ar = self._line_labels(line)
                period_lines.append({
                    "en": en, "ar": ar,
                    "amount": self._to_lyd(
                        line.price_subtotal, invoice_currency, move, lyd,
                        usd, date, rate_for_invoice
                    ),
                })

            period_subtotal = self._to_lyd(
                move.amount_untaxed, invoice_currency, move, lyd,
                usd, date, rate_for_invoice
            )
            tax_total = self._to_lyd(
                move.amount_tax, invoice_currency, move, lyd,
                usd, date, rate_for_invoice
            )
            invoice_total = self._to_lyd(
                move.amount_total, invoice_currency, move, lyd,
                usd, date, rate_for_invoice
            )
            # The sample's "Net amount" means invoice total, not the amount
            # remaining after payments. Keep the outstanding balance distinct.
            rate = report_rate or (
                usd._convert(1.0, lyd, move.company_id, date)
                if usd and lyd else 0.0
            )
            if abs(lyd_share + usd_share - 100.0) > 0.0001:
                raise UserError(_("LYD and USD payment percentages must total 100%% on invoice %s.")
                                % move.display_name)
            if rate <= 0 and usd_share:
                raise UserError(
                    _("Enter a valid LYD per USD rate for invoice %s.")
                    % move.display_name
                )
            amount_lyd = invoice_total * lyd_share / 100.0
            amount_usd = invoice_total * usd_share / 100.0 / rate if rate else 0.0

            bank = move.partner_bank_id
            bank_number = bank.acc_number if bank else ""
            has_ait = bool(bank and "ait_print_acc_number" in bank._fields)
            print_account = (
                bank.ait_print_acc_number if has_ait and bank.ait_print_acc_number
                else ("" if self._is_iban(bank_number) else bank_number)
            )
            # Never silently print a generic company name as the bank beneficiary.
            print_holder = (
                bank.ait_print_acc_holder
                if bank and "ait_print_acc_holder" in bank._fields and bank.ait_print_acc_holder
                else (bank.acc_holder_name if bank and bank.acc_holder_name else "")
            )
            print_bank = (
                bank.ait_print_bank_name
                if bank and "ait_print_bank_name" in bank._fields and bank.ait_print_bank_name
                else (bank.bank_id.name if bank and bank.bank_id else "")
            )
            print_swift = (
                bank.ait_print_swift
                if bank and "ait_print_swift" in bank._fields and bank.ait_print_swift
                else (bank.bank_bic if bank else "")
            )

            project_en, project_ar, project_no, price_list = self._project_labels(
                move, contract
            )
            signature = self._get_signatory(move)
            rows[move.id] = {
                "date": move.invoice_date or move.date,
                "reference": move.commercial_reference or "",
                "invoice_number": move.name if move.name and move.name != "/" else _("Draft"),
                "recipient": move.partner_id.name or "",
                "recipient_en": move.partner_id.with_context(lang="en_US").name or "",
                "recipient_ar": move.partner_id.with_context(lang="ar_001").name or "",
                "project": project_en,
                "project_ar": project_ar,
                "project_no": project_no,
                "price_list": price_list,
                "project_reference_display": " / ".join(
                    item for item in (project_no, price_list) if item
                ),
                "contract_no": move.contract_code or "",
                "contract_total": contract_total,
                "contract_lines": contract_lines,
                "contract_line_total": sum(l["amount"] for l in contract_lines),
                "period_lines": period_lines,
                "period_line_total": sum(l["amount"] for l in period_lines),
                "period_subtotal": period_subtotal,
                "tax_total": tax_total,
                "has_taxes": abs(tax_total) > 0.0001,
                "invoice_total": invoice_total,
                "lyd_share": lyd_share,
                "usd_share": usd_share,
                "amount_lyd": amount_lyd,
                "amount_usd": amount_usd,
                "rate": rate,
                "lyd_words_en": lyd.with_context(lang="en_US").amount_to_text(amount_lyd) if lyd else "",
                "lyd_words_ar": lyd.with_context(lang="ar_001").amount_to_text(amount_lyd) if lyd else "",
                "usd_words_en": usd.with_context(lang="en_US").amount_to_text(amount_usd) if usd else "",
                "usd_words_ar": usd.with_context(lang="ar_001").amount_to_text(amount_usd) if usd else "",
                "bank_holder": print_holder,
                "bank_name": print_bank,
                "bank_account": print_account,
                "bank_iban": bank_number if self._is_iban(bank_number) else "",
                "bank_swift": print_swift,
                "signatory_name": signature["name"],
                "signatory_title": signature["title"],
                "signatory_label": signature["label"],
                "signatory_label_ar": signature["label_ar"],
            }
        return {
            "doc_ids": moves.ids,
            "doc_model": "account.move",
            "docs": moves,
            "commercial_values": rows,
        }