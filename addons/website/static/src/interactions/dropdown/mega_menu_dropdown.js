import { getCSSVariableValue, getHtmlStyle } from "@html_editor/utils/formatting";
import { registry } from "@web/core/registry";
import { Interaction } from "@web/public/interaction";

export class MegaMenuDropdown extends Interaction {
    static selector = "header#top";
    dynamicContent = {
        ".o_mega_menu_toggle": {
            "t-on-mouseenter": this.onHoverMegaMenu,
            "t-on-mousedown": this.onTriggerMegaMenu,
            "t-on-keyup": this.onTriggerMegaMenu,
            "t-on-show.bs.dropdown": this.onMegaMenuShow,
        },
        _root: {
            "t-on-mousedown": this.onTriggerExtraMenu, // delegated to ".o_extra_menu_items"
            "t-on-keyup": this.onTriggerExtraMenu, // delegated to ".o_extra_menu_items"
        },
    };

    setup() {
        this.mobileMegaMenuToggleEls = [];
        this.desktopMegaMenuToggleEls = [];
        const megaMenuToggleEls = this.el.querySelectorAll(".o_mega_menu_toggle");
        for (const megaMenuToggleEl of megaMenuToggleEls) {
            if (megaMenuToggleEl.closest(".o_header_mobile")) {
                this.mobileMegaMenuToggleEls.push(megaMenuToggleEl);
            } else {
                this.desktopMegaMenuToggleEls.push(megaMenuToggleEl);
            }
        }
        this.useMenuContainerPosition = ["sales_one", "sales_four"].includes(
            getCSSVariableValue("header-template", getHtmlStyle(this.el.ownerDocument)).replaceAll(
                "'",
                ""
            )
        );
        this.updateActiveMenuLinks();
    }

    updateActiveMenuLinks() {
        // Prevent having several active links in the menu.
        if (this.el.querySelector(".navbar #top_menu a.nav-link.active")) {
            return;
        }
        const currentHrefWithoutHash = `${window.location.origin}${window.location.pathname}`;
        // Check and update the active state of menu items based on the current
        // page
        const megaMenuEls = this.el.querySelectorAll(".o_mega_menu");
        let matchingLink = null;
        megaMenuEls.forEach((megaMenuEl, position) => {
            const linkEls = Array.from(megaMenuEl.querySelectorAll(`a[href]:not([href="#"])`));
            matchingLink = linkEls.find((linkEl) => {
                try {
                    const url = new URL(linkEl.href);
                    return `${url.origin}${url.pathname}` === currentHrefWithoutHash;
                } catch {
                    return false;
                }
            });
            if (matchingLink) {
                const megaMenuToggleEl = megaMenuEl
                    .closest(".nav-item")
                    .querySelector(".o_mega_menu_toggle");
                // Target the corresponding link in the mobile navigation. Since the
                // mega-menu for mobile is dynamically rendered, it is not
                // accessible at this moment.
                const mobileMegaMenuToggleEl = this.el.querySelectorAll(
                    "#top_menu_collapse_mobile .top_menu .o_mega_menu_toggle"
                )[position];
                megaMenuToggleEl.classList.add("active");
                mobileMegaMenuToggleEl.classList.add("active");
            }
        });
    }

    /**
     * If the mega menu dropdown on which we are clicking/hovering does not have
     * a mega menu (i.e. it is in the other navbar), brings the corresponding
     * mega menu into it.
     *
     * @param {HTMLElement} megaMenuToggleEl
     */
    moveMegaMenu(megaMenuToggleEl) {
        const hasMegaMenu = !!megaMenuToggleEl.parentElement.querySelector(".o_mega_menu");
        if (hasMegaMenu) {
            return;
        }
        const isMobileNavbar = !!megaMenuToggleEl.closest(".o_header_mobile");
        const currentNavbarToggleEls = isMobileNavbar
            ? this.mobileMegaMenuToggleEls
            : this.desktopMegaMenuToggleEls;
        const otherNavbarToggleEls = isMobileNavbar
            ? this.desktopMegaMenuToggleEls
            : this.mobileMegaMenuToggleEls;

        const megaMenuToggleIndex = currentNavbarToggleEls.indexOf(megaMenuToggleEl);
        const previousMegaMenuToggleEl = otherNavbarToggleEls[megaMenuToggleIndex];
        const megaMenuEl = previousMegaMenuToggleEl.parentElement.querySelector(".o_mega_menu");

        // Hiding the dropdown where the mega menu comes from before moving it,
        // so everything is in a consistent state.
        Dropdown.getOrCreateInstance(previousMegaMenuToggleEl).hide();
        megaMenuToggleEl.insertAdjacentElement("afterend", megaMenuEl);
    }

    /**
     * @param {Event} ev
     */
    onTriggerMegaMenu(ev) {
        // Hoverable menus are clicked in mobile view
        if (
            this.el.classList.contains("o_hoverable_dropdown") &&
            !ev.currentTarget.closest(".o_header_mobile") &&
            ev.type !== "keyup"
        ) {
            return;
        }
        this.moveMegaMenu(ev.currentTarget);
    }

    /**
     * @param {MouseEvent} ev
     */
    onHoverMegaMenu(ev) {
        // Hoverable menus are clicked in mobile view
        const megaMenuToggleEl = ev.currentTarget;
        if (
            !this.el.classList.contains("o_hoverable_dropdown") ||
            megaMenuToggleEl.closest(".o_header_mobile")
        ) {
            return;
        }
        this.moveMegaMenu(megaMenuToggleEl);

        const megaMenuRelativeEl = megaMenuToggleEl.closest(
            this.useMenuContainerPosition ? ".o_main_nav .container" : ".navbar"
        );
        const megaMenuRelativeRect = megaMenuRelativeEl.getBoundingClientRect();

        // Position the invisible hover bridge between the toggle and the mega
        // menu to prevent the mega menu from closing unintentionally.
        const toggleRect = megaMenuToggleEl.getBoundingClientRect();
        megaMenuToggleEl.style.setProperty(
            "--o-mega-menu-bridge-height",
            `${Math.round(megaMenuRelativeRect.bottom - toggleRect.bottom)}px`
        );
        megaMenuToggleEl.style.setProperty(
            "--o-mega-menu-bridge-top",
            `${Math.round(toggleRect.bottom - megaMenuRelativeRect.top)}px`
        );
    }

    /**
     * Delegatation to the ".o_extra_menu_items" element(s)
     * The ".o_extra_menu_items" elements may not be on the page at all time
     *
     * @param {Event} ev
     */
    onTriggerExtraMenu(ev) {
        if (!ev.target.closest(".o_extra_menu_items")) {
            return;
        }
        const megaMenuToggleEls = ev.target
            .closest(".o_extra_menu_items")
            .querySelectorAll(".o_mega_menu_toggle");
        megaMenuToggleEls.forEach((el) => this.moveMegaMenu(el));
    }

    /**
     * Called when a mega menu dropdown is about to be shown.
     *
     * @private
     * @param {Event} ev
     */
    onMegaMenuShow(ev) {
        const megaMenuToggleEl = ev.currentTarget;
        if (megaMenuToggleEl.closest(".o_header_mobile") || !this.useMenuContainerPosition) {
            return;
        }
        const megaMenuRelativeEl = megaMenuToggleEl.closest(".o_main_nav .container");
        const megaMenuRelativeRect = megaMenuRelativeEl.getBoundingClientRect();
        // Ensure the mega menu is in the correct navbar before accessing it.
        // This is necessary because show.bs.dropdown can fire before
        // onHoverMegaMenu (which normally handles the move), particularly
        // when switching from mobile to desktop view.
        this.moveMegaMenu(megaMenuToggleEl);
        const megaMenuEl = megaMenuToggleEl.parentElement.querySelector(".o_mega_menu");
        megaMenuEl.style.top = `${megaMenuRelativeRect.bottom}px`;
    }
}

registry.category("public.interactions").add("website.mega_menu_dropdown", MegaMenuDropdown);
