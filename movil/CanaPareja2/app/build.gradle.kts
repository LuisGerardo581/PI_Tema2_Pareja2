// Basado en el ejemplo oficial de LiteRT (image_classification/android).
// Le quitamos Compose, CameraX y la descarga de los modelos EfficientNet;
// dejamos solo LiteRT, que es lo que necesita nuestro modelo.
plugins {
    alias(libs.plugins.androidApplication)
    alias(libs.plugins.jetbrainsKotlinAndroid)
}

android {
    namespace = "mx.tecnm.valles.cana"
    compileSdk = 36

    defaultConfig {
        applicationId = "mx.tecnm.valles.cana"
        minSdk = 24
        // targetSdk 34 a proposito: con 35 o mas Android obliga el modo "edge-to-edge"
        // y la pantalla quedaria debajo de la barra de estado
        targetSdk = 34
        versionCode = 1
        versionName = "1.0"
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro"
            )
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_11
        targetCompatibility = JavaVersion.VERSION_11
    }
    kotlinOptions {
        jvmTarget = "11"
    }
    // los .tflite no se deben comprimir dentro del apk para poder leerlos con loadMappedFile
    androidResources {
        noCompress += "tflite"
    }
}

dependencies {
    implementation(libs.litert)
    implementation(libs.litert.support)
    // FileProvider, para que la camara guarde la foto completa en un archivo de la app
    implementation(libs.androidx.core)
}
