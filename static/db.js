// Each tab holds its own random key. Persist ciphertext only, including the PDF.
let db, key, id;
function transact(run) {
  return new Promise((resolve, reject) => {
    const tx = db.transaction("documents", "readwrite");
    const request = run(tx.objectStore("documents"));
    tx.oncomplete = () => resolve(request?.result);
    tx.onabort = () =>
      reject(
        Error("Browser storage unavailable. Check free space and permissions."),
      );
  });
}
const crypt = (iv) => ({ name: "AES-GCM", iv });
export async function restore() {
  db = await new Promise((resolve, reject) => {
    const open = indexedDB.open("evidlens", 1);
    open.onupgradeneeded = () =>
      open.result
        .createObjectStore("documents")
        .createIndex("expiry", "expires");
    open.onsuccess = () => resolve(open.result);
    open.onerror = () => reject(open.error);
  });
  await transact((store) => {
    const cur = store
      .index("expiry")
      .openCursor(IDBKeyRange.upperBound(Date.now()));
    cur.onsuccess = () => {
      const c = cur.result;
      if (c) {
        c.delete();
        c.continue();
      }
    };
  });
  if (!sessionStorage.lens) {
    const k = await crypto.subtle.generateKey(
      { name: "AES-GCM", length: 256 },
      true,
      ["encrypt", "decrypt"],
    );
    sessionStorage.lens = JSON.stringify([
      crypto.randomUUID(),
      await crypto.subtle.exportKey("jwk", k),
    ]);
  }
  const [owner, jwk] = JSON.parse(sessionStorage.lens);
  id = owner;
  key = await crypto.subtle.importKey("jwk", jwk, "AES-GCM", false, [
    "encrypt",
    "decrypt",
  ]);
  const row = await transact((s) => s.get(id));
  if (!row) return;
  const bytes = await crypto.subtle.decrypt(crypt(row.iv), key, row.payload);
  const json = new TextDecoder().decode(bytes.slice(0, row.offset));
  const data = JSON.parse(json);
  return {
    ...data,
    file: new File([bytes.slice(row.offset)], data.name, {
      type: "application/pdf",
    }),
  };
}
let queue = Promise.resolve();
export function save({ file, ...data }) {
  const meta = JSON.stringify({ ...data, name: file.name });
  queue = queue
    .catch(() => {})
    .then(async () => {
      const iv = crypto.getRandomValues(new Uint8Array(12));
      const blob = new Blob([meta, file]);
      const payload = await crypto.subtle.encrypt(
        crypt(iv),
        key,
        await blob.arrayBuffer(),
      );
      return transact((s) =>
        s.put(
          { payload, expires: data.expires, offset: blob.size - file.size, iv },
          id,
        ),
      );
    });
  return queue;
}
export async function remove() {
  await queue.catch(() => {});
  await transact((s) => s.delete(id));
  sessionStorage.removeItem("lens");
}
