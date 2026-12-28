from torch import nn
from airwrite.features import LABELS


def block(inputs, outputs, kernel):
    return nn.Sequential(
        nn.Conv2d(inputs, outputs, (1, kernel), padding=(0, kernel // 2), bias=False),
        nn.BatchNorm2d(outputs),
        nn.ReLU(),
    )


def airwrite(classes=len(LABELS)):
    # NCHW, height=1. Only convolve and pool along time.
    return nn.Sequential(
        block(6, 32, 5), nn.MaxPool2d((1, 2)),
        block(32, 64, 3), nn.MaxPool2d((1, 2)),
        block(64, 128, 3), nn.AdaptiveAvgPool2d(1),
        nn.Flatten(), nn.Dropout(0.2), nn.Linear(128, classes),
    )
