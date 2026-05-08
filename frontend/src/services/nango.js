import Nango from "@nangohq/frontend";

const nango = new Nango();

export function openNangoConnect({ sessionToken, onEvent }) {
  if (!sessionToken) {
    throw new Error("sessionToken is required");
  }

  const connect = nango.openConnectUI({
    onEvent: (event) => {
      if (typeof onEvent === "function") {
        onEvent(event);
      }
    },
  });

  connect.setSessionToken(sessionToken);
  return connect;
}
