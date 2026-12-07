// three/cast.tsx — dàn diễn viên dùng chung cho MỌI shot của video (DIRECTOR viết, agent cảnh chỉ import).
// Mỗi vai = một component bọc <Actor> với look / scale / acc cố định, để mọi shot vẽ vai giống hệt nhau.
// Shot dùng: import { Dad, Kid } from "./cast";  <Dad t={t} at={[0, 1]} rotz={0} act={[{ do: "talk", from: 1.2, to: 2.6 }]} face="laugh" />
// name = tên vai, bước kiểm chồng hình in ra tên này.
import { Actor, type ActorProps, type Look } from "@robo3d";

type P = Omit<ActorProps, "look">;

export const DAD: Look = {
  skin: "#f7d21e", shirt: "#2f6fe0", pants: "#2a2a33", shoes: "#111114",
  hair: "short", hairColor: "#3a2a1a", trim: "#ffffff", face: "smile",
};
export const KID: Look = {
  skin: "#f7d21e", shirt: "#ff9a1f", pants: "#2f4f8f", shoes: "#e84a3c",
  hair: "spiky", hairColor: "#e8a91a", hairLight: "#ffe066", headScale: 1.2, face: "happy",
};

/** Bố: áo xanh, đeo kính. */
export const Dad = (p: P) => <Actor name="Bố" {...p} look={DAD} acc={{ glasses: "#1d1d22", ...p.acc }} />;
/** Con: nhỏ (scale 0.8), tóc vàng tua tủa. */
export const Kid = (p: P) => <Actor name="Con" {...p} look={KID} scale={0.8} />;
