"""Page object for the MiniCase review page. Waits use Playwright expect/wait_for only."""

from playwright.sync_api import Locator, Page, expect


class ReviewPage:
    def __init__(self, page: Page):
        self.page = page

    def goto(self):
        self.page.goto("/")
        expect(self.page.locator("#role")).to_be_visible()

    def select_role(self, label: str):
        self.page.locator("#role").select_option(label=label)

    def extract_report(self, text: str):
        self.page.locator("#report-text").fill(text)
        self.page.locator("#extract-btn").click()
        expect(self.page.locator("#create-btn")).to_be_enabled()

    def create_from_report(self, text: str) -> str:
        self.extract_report(text)
        self.page.locator("#create-btn").click()
        case_id = self.page.locator("#case-id")
        expect(case_id).not_to_be_empty()
        return case_id.inner_text()

    def open_case(self, case_id: str):
        self.page.locator(f'#case-list tbody tr[data-case-id="{case_id}"]').click()
        expect(self.page.locator("#case-id")).to_have_text(case_id)

    def reload_and_open(self, case_id: str):
        self.page.reload()
        self.open_case(case_id)

    def scalars(self) -> dict:
        return {name: self.page.locator(f"#{name}").input_value()
                for name in ("receipt_date", "reporter_type", "patient_age")}

    def events(self) -> dict[int, dict]:
        out = {}
        for row in self.page.locator("#events tbody tr[data-record-id]").all():
            rid = row.get_attribute("data-record-id")
            if not rid:
                continue
            out[int(rid)] = {
                "term": row.get_by_label("Reported Term", exact=True).input_value(),
                "serious": row.get_by_label("Serious", exact=True).is_checked(),
                "onset_date": row.get_by_label("Onset Date", exact=True).input_value() or None,
            }
        return out

    def _row(self, record_id: int) -> Locator:
        return self.page.locator(f'#events tbody tr[data-record-id="{record_id}"]')

    def set_patient_age(self, value: str):
        self.page.locator("#patient_age").fill(value)

    def add_event(self, term: str, serious: bool, onset: str | None):
        self.page.locator("#add-event").click()
        row = self.page.locator("#events tbody tr").last
        row.get_by_label("Reported Term", exact=True).fill(term)
        row.get_by_label("Serious", exact=True).set_checked(serious)
        if onset:
            row.get_by_label("Onset Date", exact=True).fill(onset)

    def edit_event(self, record_id: int, *, term=None, serious=None):
        row = self._row(record_id)
        if term is not None:
            row.get_by_label("Reported Term", exact=True).fill(term)
        if serious is not None:
            row.get_by_label("Serious", exact=True).set_checked(serious)

    def delete_event(self, record_id: int):
        row = self._row(record_id)
        row.get_by_role("button", name="Delete").click()
        expect(row).to_have_count(0)

    def save(self) -> int:
        with self.page.expect_response(
            lambda r: r.request.method == "PATCH" and "/cases/" in r.url
        ) as info:
            self.page.locator("#save-btn").click()
        return info.value.status

    def message(self) -> Locator:
        return self.page.locator("#message")
