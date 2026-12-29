import { queryGeneric as query, mutationGeneric as mutation } from "convex/server";
import { v } from "convex/values";

function check(code) {
  if (!process.env.SYNC_CODE || code !== process.env.SYNC_CODE) throw new Error("Wrong passcode");
}
export const load = query({
  args: { code: v.string() },
  handler: async (ctx, { code }) => {
    check(code);
    const r = await ctx.db.query("records").first();
    return r ? { data: r.data, rev: r.rev } : { data: null, rev: 0 };
  },
});
export const save = mutation({
  args: { code: v.string(), data: v.string(), rev: v.number() },
  handler: async (ctx, { code, data, rev }) => {
    check(code);
    const r = await ctx.db.query("records").first();
    if ((r?.rev ?? 0) !== rev) return false; // another device saved first
    if (r) await ctx.db.patch(r._id, { data, rev: rev + 1 });
    else await ctx.db.insert("records", { data, rev: 1 });
    return true;
  },
});
