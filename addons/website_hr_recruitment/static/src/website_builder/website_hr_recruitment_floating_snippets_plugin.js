import { Plugin } from "@html_editor/plugin";
import { withSequence } from "@html_editor/utils/resource";
import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";

const JOB_PAGE_CONTAINER_SELECTOR = ".js_hr_recruitment [data-oe-field='website_description']";
const JOBS_PAGE_CONTAINER_SELECTOR = "#oe_structure_hr_recruitment_index_bottom";

export class WebsiteHrRecruitmentFloatingSnippetsPlugin extends Plugin {
    static id = "websiteHrRecruitmentFloatingSnippets";

    resources = {
        floating_snippet_scope_providers: [
            withSequence(35, {
                label: _t("This job"),
                containerSelector: JOB_PAGE_CONTAINER_SELECTOR,
                isThisPage: true,
            }),
            withSequence(30, {
                label: _t("This page"),
                containerSelector: JOBS_PAGE_CONTAINER_SELECTOR,
                isThisPage: true,
            }),
            withSequence(5, {
                label: _t("All jobs"),
                containerSelector:
                    "#oe_structure_hr_recruitment_index_2, #oe_structure_hr_recruitment_index_1, #oe_structure_hr_recruitment_index_0",
            }),
        ],
        on_snippet_dropped_handlers: this.onSnippetDropped.bind(this),
    };

    setup() {
        this.snippetSelectors = this.getResource("floating_snippets_selectors").join(", ");
    }

    onSnippetDropped({ snippetEl, dragState }) {
        // If snippet is inserted into the job description without being
        // dragged, we should move it outside of it, in order not to show it on
        // shared pages, as for example /jobs page shows the job's description,
        // therefore the snippet will be shown as well.
        if (
            !snippetEl.matches(this.snippetSelectors) ||
            Object.keys(dragState).length ||
            !snippetEl.closest("[data-oe-expression='job.description']")
        ) {
            return;
        }
        // Container where the snippet should be on the /jobs page.
        const jobsPageContainerEl = this.editable.querySelector(JOBS_PAGE_CONTAINER_SELECTOR);
        if (jobsPageContainerEl) {
            jobsPageContainerEl.insertAdjacentElement("beforeend", snippetEl);
            return;
        }
        // Container where the snippet should be on a specific /job page.
        const jobPageContainerEl = this.editable.querySelector(JOB_PAGE_CONTAINER_SELECTOR);
        if (jobPageContainerEl) {
            jobPageContainerEl.insertAdjacentElement("beforeend", snippetEl);
        }
    }
}

registry
    .category("website-plugins")
    .add(WebsiteHrRecruitmentFloatingSnippetsPlugin.id, WebsiteHrRecruitmentFloatingSnippetsPlugin);
