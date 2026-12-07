import React from "react";
import { Modal, Platform } from "react-native";
import { act, fireEvent, render } from "@testing-library/react-native";
import { AccountMenu } from "../AccountMenu";
import { DEFAULT_LOGIN_PROFILE } from "../accountProfileSettings";
import type { MobileBridgeAccount } from "../useBridgeAccount";

test("iOS opens authentication only after its account modal is dismissed", () => {
  jest.useFakeTimers();
  const previous = Platform.OS;
  Platform.OS = "ios";
  try {
    const login = jest.fn();
    const account = {
      profile: DEFAULT_LOGIN_PROFILE, loaded: true, statusReady: true, busy: false,
      status: { state: "signed_out" }, error: null, login: jest.fn(),
      logout: jest.fn(), update: jest.fn(),
    } as MobileBridgeAccount;
    const screen = render(<AccountMenu account={account} onLogin={login} onSettings={() => {}} />);
    fireEvent.press(screen.getByTestId("global-account-menu"));
    fireEvent.press(screen.getByTestId("global-account-login"));
    act(() => jest.advanceTimersByTime(1000));
    expect(login).not.toHaveBeenCalled();
    fireEvent(screen.UNSAFE_getByType(Modal), "dismiss");
    expect(login).toHaveBeenCalledTimes(1);
    fireEvent(screen.UNSAFE_getByType(Modal), "dismiss");
    expect(login).toHaveBeenCalledTimes(1);
    screen.unmount();
  } finally {
    Platform.OS = previous;
    jest.useRealTimers();
  }
});