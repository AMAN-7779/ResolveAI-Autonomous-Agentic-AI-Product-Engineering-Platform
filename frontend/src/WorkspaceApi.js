export async function request(path, token, body) {
  const response = await fetch("/api/" + path, {
    method: body === undefined ? "GET" : "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Relay-Request": "workspace",
      ...(token && token !== "cookie" ? {Authorization: "Bearer " + token} : {}),
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const result = await response.json();
  if (!response.ok)
    throw new Error(
      typeof result.detail === "string"
        ? result.detail
        : "Check the information you entered.",
    );
  return result;
}

export const demoToken = (role) =>
  "demo-" + role.toLowerCase().replaceAll(" ", "-");
export const formatTime = (value) =>
  new Date(value).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
export const money = (amount) => "₹" + Number(amount).toLocaleString("en-IN");
