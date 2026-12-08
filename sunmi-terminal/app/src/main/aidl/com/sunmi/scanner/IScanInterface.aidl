package com.sunmi.scanner;
import android.view.KeyEvent;
// SUNMI Scanner User Guide, service interface section 2.3; transaction order matters.
interface IScanInterface {
    void sendKeyEvent(in KeyEvent key);
    void scan();
    void stop();
    int getScannerModel();
}
