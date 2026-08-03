import { BaseOptionComponent } from "@html_builder/core/base_option_component";
import { registry } from "@web/core/registry";
import { convertCSSColorToRgba } from "@web/core/utils/colors";
import { useDomState } from "@html_builder/core/utils";

export class HeaderTemplateOption extends BaseOptionComponent {
    static id = "header_template_option";
    static template = "website.HeaderTemplateOption";
    static dependencies = ["headerOption"];

    setup() {
        super.setup();
        this.headerTemplates = this.dependencies.headerOption.getHeaderTemplates();
        this.blurState = useDomState((editingElement) => ({
            show: isHeaderBgBlurAvailable(editingElement),
        }));
    }

    hasSomeOptions(opts) {
        return opts.some((opt) => this.isActiveItem(opt));
    }
}

registry.category("website-options").add(HeaderTemplateOption.id, HeaderTemplateOption);

export class HeaderTemplateChoice extends BaseOptionComponent {
    static template = "website.HeaderTemplateChoice";
    static props = {
        title: String,
        views: Array,
        varName: String,
        imgSrc: String,
        id: String,
        menuShadowClass: String,
        defaultAlignment: { type: Object, optional: true },
    };
}

/**
 * Checks whether the header background blur is available.
 *
 * A background blur is only visible when the header background is at least
 * partially transparent.
 *
 * @param {HTMLElement} editingElement
 * @returns {boolean}
 */
export function isHeaderBgBlurAvailable(editingElement) {
    const headerNavEl = editingElement.querySelector("nav");
    if (!headerNavEl) {
        return false;
    }
    const navStyle = getComputedStyle(headerNavEl);
    const bgColor = navStyle.getPropertyValue("background-color");
    let bgGradient = navStyle.getPropertyValue("background-image");
    bgGradient = bgGradient === "none" ? "" : bgGradient;
    // Should be available if no color is defined (fully transparent).
    if (!bgColor && !bgGradient) {
        return true;
    }

    const bgColorOpacity = convertCSSColorToRgba(bgColor).opacity;
    if (bgColorOpacity === 100) {
        return false;
    } else if (!bgGradient) {
        return true;
    }

    const hasRgbaOpacity = /rgba/i.test(bgGradient);
    // Check if there is at least one hex color with opacity.
    const hasHexOpacity = !!bgGradient
        .match(/#[0-9a-f]{8}/gi)
        ?.some((hex) => hex.slice(-2).toLowerCase() !== "ff");
    return hasRgbaOpacity || hasHexOpacity;
}
