// Dàn diễn viên "Chuyện nhà Bá Thước #1" (shotlist video_20261129_1121) — dựng trên <Actor> của lib.
import type { Look } from "../lib/Roblox";
import { Actor, type ActorProps, Notebook, Sweat } from "../lib/actor";

export { Notebook, Sweat };

const SKIN = "#f7d21e";

export const LOOKS = {
  bo: { skin: SKIN, shirt: "#22222a", pants: "#22222a", shoes: "#111114", hair: "gray", hairColor: "#dcdce6", face: "smile" },
  me: { skin: SKIN, shirt: "#ff8fc0", pants: "#ff8fc0", shoes: "#c2185b", hair: "short", hairColor: "#7a4a2a", face: "smile", trim: "#ffffff" },
  bt: {
    skin: SKIN, shirt: "#1f3a5f", pants: "#2a3a8f", shoes: "#e84a3c", hair: "spiky", hairColor: "#e8a91a", hairLight: "#ffe066",
    face: "happy", trim: "#eef2f8", belt: "#6b4022", headScale: 1.15,
  },
  co: { skin: SKIN, shirt: "#b07bff", pants: "#1d1d22", shoes: "#1d1d22", hair: "pigtails", hairColor: "#e8a23a", face: "sleep", bags: true },
  bi: { skin: SKIN, shirt: "#ff6a3d", pants: "#2f4f8f", shoes: "#ffffff", hair: "cap", hairColor: "#1d1d22", face: "happy" },
  bay: { skin: SKIN, shirt: "#e9e2cf", pants: "#6b5a45", shoes: "#3a2a22", hair: "gray", hairColor: "#e6e6ee", face: "smile" },
} satisfies Record<string, Look>;

type P = Omit<ActorProps, "look">;

/** Bố: đồ đen, tóc bạc dài lê sàn; cape = "vào vai" (áo choàng chăn sao + mặt nghiêm). */
export const Bo = ({ cape, sway, hairLen, trail, flow, ...a }: P & { cape?: boolean; sway?: number; hairLen?: number; trail?: boolean; flow?: number }) => (
  <Actor
    {...a}
    look={LOOKS.bo}
    face={a.face ?? (cape ? "stern" : undefined)}
    acc={{ longHair: { len: hairLen, trail, flow }, cape: cape ? { dots: "#ffd84a", sway } : undefined }}
  />
);

/** Mẹ: đồ hồng, bím tóc dài, váy, nơ khổng lồ. */
export const Me = ({ wobble, ...a }: P & { wobble?: number }) => (
  <Actor {...a} look={LOOKS.me} acc={{ bow: { wobble }, braid: {}, skirt: "#ff6fae" }} />
);

/** Bá Thước: tóc vàng tua tủa, thước gỗ sau lưng. */
export const BaThuoc = ({ ruler, ...a }: P & { ruler?: boolean }) => <Actor {...a} look={LOOKS.bt} scale={0.8} acc={{ ruler: ruler !== false }} />;

export const CoGiao = (a: P) => <Actor {...a} look={LOOKS.co} />;
export const Bi = (a: P) => <Actor {...a} look={LOOKS.bi} scale={0.65} />;
export const OngBay = (a: P) => <Actor {...a} look={LOOKS.bay} />;

const VILLAGER_SHIRTS = ["#3fd0ff", "#7be06a", "#ffd23a", "#ff6d8f"];
export const Villager = ({ i, ...a }: P & { i: number }) => (
  <Actor
    {...a}
    scale={0.7}
    look={{
      skin: SKIN,
      shirt: VILLAGER_SHIRTS[i % 4],
      pants: i % 2 ? "#2f3f6f" : "#3a3a44",
      shoes: "#222222",
      hair: (["short", "cap", "pigtails", "short"] as const)[i % 4],
      hairColor: ["#3a2a1a", "#1d1d22", "#e8a23a", "#7a4a2a"][i % 4],
      face: "smile",
    }}
  />
);
