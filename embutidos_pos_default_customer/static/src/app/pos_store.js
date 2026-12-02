import { PosStore } from "@point_of_sale/app/services/pos_store";
import { patch } from "@web/core/utils/patch";

patch(PosStore.prototype, {
    // @Override
    getDefaultPartnerId() {
        return this.config._default_partner_id || super.getDefaultPartnerId();
    },
});
