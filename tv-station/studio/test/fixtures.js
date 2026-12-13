// Made-up answers shaped as the studio's API gives them (tv-station/app.py studio_get).
export const model = {
  schema: 2, network_tier_shown: false,
  networks: [{ id: "main", name: "Home TV", pack: "station", logo: "", overrides: {}, pack_name: "Harbour pack" }],
  channels: [{ id: "aaaaaaaa", name: "Comedy", network: "main", overrides: {} }, { id: "bbbbbbbb", name: "Films", network: "main", overrides: { corner: "top_left" } }],
};
export const two = { ...model, network_tier_shown: true, networks: [...model.networks, { id: "kids", name: "Kids", pack: "", logo: "", overrides: {}, pack_name: "" }] };
const e = (value, origin = "pack") => ({ value, origin });
export const values = {
  dog_kind: e("channel_logo"), dog_corner: e("top_left", "channel"), dog_size: e("medium"), dog_margin: e("medium"), dog_opacity: e(80, "network"), dog_when: e("always"),
  dog_fade_in: e(0), dog_clock: e(false), dog_label: e("new_repeat"), dog_plate: e(true), dog_strap_start: e(true), dog_strap_end: e(true), dog_strap_seconds: e(30), dog_cards: e(true),
};
export const fields = [
  { key: "dog_corner", label: "Corner", kind: "choice", section: "branding", hint: "Where it sits.", choices: [{ value: "top_left", label: "Top left" }, { value: "top_right", label: "Top right" }] },
  { key: "dog_opacity", label: "Opacity", kind: "number", min: 30, max: 100, unit: "%", section: "branding" },
  { key: "dog_clock", label: "Clock", kind: "switch", section: "branding", hint: "The time beside the corner logo." },
];
export const programmes = [{ id: "g1", title: "Harbour lights", kind: "Series", flag: "auto" }, { id: "g2", title: "A quiet harbour", kind: "Film", flag: "new" }];
