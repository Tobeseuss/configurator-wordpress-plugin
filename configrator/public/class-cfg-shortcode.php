<?php
/**
 * شورت‌کد صفحه ابزار [configrator_tool].
 *
 * @package configrator
 */

if ( ! defined( 'ABSPATH' ) ) {
        exit;
}

class Configrator_Shortcode {

        public static function init() {
                add_shortcode( 'configrator_tool', array( __CLASS__, 'render' ) );
                add_action( 'wp_enqueue_scripts', array( __CLASS__, 'enqueue' ) );
        }

        public static function enqueue() {
                wp_register_style( 'configrator', CONFIGRATOR_URL . 'assets/css/configrator.css', array(), CONFIGRATOR_VERSION );
                wp_register_script( 'configrator', CONFIGRATOR_URL . 'assets/js/configrator.js', array(), CONFIGRATOR_VERSION, true );
        }

        public static function render() {
                if ( ! is_user_logged_in() ) {
                        return '<div class="cfg-tool" dir="' . esc_attr( Configrator_I18n::dir() ) . '"><p>' . esc_html( Configrator_I18n::t( 'login_required' ) ) . '</p></div>';
                }
                wp_enqueue_style( 'configrator' );
                wp_enqueue_script( 'configrator' );

                $s = Configrator_Settings::all();
                $auto_ip = '' !== $s['wp_lan_ip'] ? $s['wp_lan_ip'] : ( isset( $_SERVER['SERVER_ADDR'] ) ? $_SERVER['SERVER_ADDR'] : '' );
                $is_admin = current_user_can( 'manage_options' );
                $t  = function ( $k ) { return Configrator_I18n::t( $k ); };
                $dir = Configrator_I18n::dir();

                wp_localize_script( 'configrator', 'ConfigratorCfg', array(
                        'rest'      => esc_url_raw( rest_url( 'configrator/v1' ) ),
                        'nonce'     => wp_create_nonce( 'wp_rest' ),
                        'defaultIp' => $s['default_modem_ip'],
                        'wpIp'      => $auto_ip,
                        'rebootTimeout' => (int) $s['reboot_timeout'],
                        'isAdmin'   => $is_admin ? 1 : 0,
                        'dir'       => $dir,
                        'lang'      => Configrator_I18n::lang(),
                        'i18n'      => Configrator_I18n::js_dict(),
                ) );

                ob_start();
                ?>
                <div class="cfg-tool" dir="<?php echo esc_attr( $dir ); ?>" id="cfg-tool">
                        <div class="cfg-head">
                                <h3><?php Configrator_I18n::e( 'plugin_tagline' ); ?></h3>
                                <p class="cfg-hint"><?php Configrator_I18n::e( 'offline_note' ); ?></p>
                        </div>

                        <div class="cfg-row">
                                <label for="cfg-host"><?php Configrator_I18n::e( 'host_label' ); ?>:</label>
                                <input type="text" id="cfg-host" value="<?php echo esc_attr( $s['default_modem_ip'] ); ?>">
                                <button type="button" class="cfg-btn" id="cfg-ping"><?php Configrator_I18n::e( 'conn_test' ); ?></button>
                                <button type="button" class="cfg-btn" id="cfg-detect"><?php Configrator_I18n::e( 'detect_btn' ); ?></button>
                        </div>
                        <div id="cfg-ping-result" class="cfg-ping cfg-hidden"></div>

                        <div id="cfg-detect-result" class="cfg-card cfg-hidden"></div>

                        <div class="cfg-row" id="cfg-model-row" style="display:none">
                                <label for="cfg-model-manual"><?php Configrator_I18n::e( 'model_manual_admin' ); ?>:</label>
                                <select id="cfg-model-manual" class="cfg-profile-select"></select>
                                <span class="cfg-hint"><?php Configrator_I18n::e( 'auto_detect_note' ); ?></span>
                        </div>

                        <div class="cfg-row" id="cfg-profile-row" style="display:none">
                                <label for="cfg-profile"><?php Configrator_I18n::e( 'profile_select' ); ?>:</label>
                                <select id="cfg-profile" class="cfg-profile-select"></select>
                        </div>

                        <div class="cfg-row">
                                <button type="button" class="cfg-btn cfg-primary" id="cfg-apply" disabled><?php Configrator_I18n::e( 'apply_btn' ); ?></button>
                        </div>

                        <div id="cfg-progress" class="cfg-hidden">
                                <div class="cfg-progress"><div class="cfg-progress-bar" id="cfg-progress-bar"></div></div>
                                <ul class="cfg-steps">
                                        <li data-step="prepare"><?php Configrator_I18n::e( 'preparing' ); ?></li>
                                        <li data-step="flash"><?php Configrator_I18n::e( 'flashing' ); ?></li>
                                        <li data-step="wait"><?php Configrator_I18n::e( 'waiting' ); ?></li>
                                        <li data-step="verify"><?php Configrator_I18n::e( 'verifying' ); ?></li>
                                </ul>
                                <div id="cfg-progress-log" class="cfg-log"></div>
                        </div>

                        <div id="cfg-final" class="cfg-hidden"></div>
                </div>
                <?php
                return ob_get_clean();
        }
}
