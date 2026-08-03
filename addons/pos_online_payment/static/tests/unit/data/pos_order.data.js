import { patch } from "@web/core/utils/patch";
import { roundPrecision } from "@web/core/utils/numbers";
import { PosOrder } from "@point_of_sale/../tests/unit/data/pos_order.data";

patch(PosOrder.prototype, {
    /**
     * Mock of `pos.order.get_and_set_online_payments_data`.
     *
     * Online payment lines are never sent to the backend while the order is in draft
     * (they are stripped by `serializeForORM`), so the unpaid amount is the total
     * minus the payment lines actually stored here. An online payment is only taken
     * into account once it has an `online_account_payment_id`, which nothing sets in
     * these tests: no online payment is ever completed.
     */
    get_and_set_online_payments_data(orderId, next_online_payment_amount = false) {
        const [order] = this.browse(orderId);
        if (["paid", "done"].includes(order.state)) {
            return { id: order.id, paid_order: this.read([order.id], [], false) };
        }

        const payments = this.env["pos.payment"].read(
            order.payment_ids,
            ["amount", "payment_method_id", "online_account_payment_id"],
            false
        );
        const onlinePayments = payments
            .filter((payment) => payment.online_account_payment_id)
            .map(({ payment_method_id, amount }) => ({ payment_method_id, amount }));
        const amountPaid = payments.reduce((total, payment) => total + payment.amount, 0);
        const data = {
            id: order.id,
            online_payments: onlinePayments,
            amount_unpaid: roundPrecision(order.amount_total - amountPaid, 0.01),
        };

        // The backend gives up on the order (and on its pending online payment lines)
        // when the cashier asks for an online payment of 0 while none was ever made.
        if (
            typeof next_online_payment_amount === "number" &&
            next_online_payment_amount === 0 &&
            onlinePayments.length === 0 &&
            order.state === "draft"
        ) {
            data.deleted = true;
        }
        return data;
    },
});
