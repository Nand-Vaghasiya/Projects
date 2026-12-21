/** @odoo-module **/
import { Component, onWillStart, useState } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { registry } from "@web/core/registry";

export class Desk extends Component {
    static template = "benchline.Desk";
    static props = ["*"];
    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({ data: [], query: "", filter: "All" });
        this.lanes = {draft: "Intake", confirmed: "Confirmed", under_repair: "On the bench"};
        this.filters = ["All", "Overdue", "Repeat", "Unbooked"];
        onWillStart(() => this.reload());
    }
    async reload() {
        this.state.data = await this.orm.call("repair.order", "service_queue", []);
    }
    matches(row, filter) {
        return filter === "All" || (filter === "Repeat" && row.repeat) ||
            (filter === "Overdue" && row.minutes < 0) || (filter === "Unbooked" && !row.booked);
    }
    get rows() {
        const q = this.state.query.trim().toLowerCase();
        return this.state.data.filter(row => this.matches(row, this.state.filter) &&
            [row.name, row.item, row.fault, row.owner].some(value => value.toLowerCase().includes(q)));
    }
    time(minutes) {
        const n = Math.abs(minutes);
        return Math.floor(n / 60) + "h " + n % 60 + "m " + (minutes < 0 ? "late" : "left");
    }
    open(id) {
        return this.action.doAction({
            type: "ir.actions.act_window", res_model: "repair.order",
            views: [[false, "form"]], res_id: id || false, target: "new",
        }, {onClose: () => this.reload()});
    }
}
registry.category("actions").add("benchline.queue", Desk);
